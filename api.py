"""HTTP API for the Strick Analysis web dashboard."""

import ast
import logging
import math
import os
import re
import tempfile
import threading
import time as time_module
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from config.settings import ANALYSIS_CONFIG
from modules.espn_scraper import ESPNSoccerScraper
from modules.espn_model import analyze_espn_fixture, load_trained_model
from modules.played_matches_filter import PlayedMatchesFilter
from modules.player_stats import parse_completed_match_stats, parse_season_roster
from modules.real_data_provider import RealDataProvider


app = FastAPI(title="Strick Analysis API", version="1.0.0")
allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "STRICK_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

_refresh_lock = threading.Lock()
_player_stats_lock = threading.Lock()
_player_stats_cache: dict[str, tuple[datetime, dict[str, Any]]] = {}
_results_path = Path(ANALYSIS_CONFIG["csv_filename"])
_MATCH_HISTORY_LIMIT = 500
_NON_ARCHIVABLE_STATUSES = {"CANCELLED", "CANCELED", "POSTPONED"}
_MAX_RESULT_SCOREBOARD_REQUESTS = 40
_RESULT_RETRY_INTERVAL = timedelta(hours=6)
_RESULT_ERROR_RETRY_INTERVAL = timedelta(minutes=5)
_ESPN_SCOREBOARD_MAX_ATTEMPTS = 3
_TERMINAL_RESULT_STATUSES = {"FINAL", "POSTPONED", "CANCELLED", "UNAVAILABLE"}


def _history_path() -> Path:
    suffix = _results_path.suffix or ".csv"
    return _results_path.with_name(f"{_results_path.stem}.history{suffix}")


def _normalize_saved_espn_id(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return str(int(value))
    identifier = str(value).strip()
    if re.fullmatch(r"\d+\.0", identifier):
        identifier = identifier[:-2]
    return identifier or None


def _normalize_saved_data_coverage(value: Any) -> dict[str, Any] | None:
    if isinstance(value, str) and value.strip():
        try:
            value = ast.literal_eval(value)
        except (SyntaxError, ValueError):
            logging.warning("Ignoring malformed saved match data coverage.")
            return None
    if not isinstance(value, dict):
        return None
    if not isinstance(value.get("home_team"), dict) or not isinstance(value.get("away_team"), dict):
        logging.warning("Ignoring incomplete saved match data coverage.")
        return None
    return value


def _read_match_file(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []

    try:
        dataframe = pd.read_csv(path)
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        logging.exception("Could not read saved match data from %s", path)
        raise HTTPException(status_code=500, detail="Impossible de lire les matchs enregistrés.") from exc

    records = dataframe.astype(object).where(pd.notna(dataframe), None).to_dict("records")
    for record in records:
        for field in ("match_id", "home_team_id", "away_team_id"):
            if field in record:
                record[field] = _normalize_saved_espn_id(record[field])
        if "data_coverage" in record:
            record["data_coverage"] = _normalize_saved_data_coverage(
                record["data_coverage"]
            )
    return records


def _match_identity(match: dict[str, Any]) -> str:
    match_id = str(match.get("match_id") or "").strip()
    if match_id and match_id.lower() not in {"nan", "none"}:
        return match_id
    return "|".join(
        str(match.get(field) or "").strip().lower()
        for field in ("match_date", "league_id", "league", "home_team", "away_team")
    )


def _is_past_proposal(match: dict[str, Any], now: datetime | None = None) -> bool:
    status = str(match.get("status") or "").strip().upper().replace(" ", "_")
    if status in _NON_ARCHIVABLE_STATUSES:
        return False

    current_time = now or datetime.now().astimezone()
    kickoff_text = str(match.get("kickoff_utc") or "").strip()
    if kickoff_text:
        try:
            kickoff = datetime.fromisoformat(kickoff_text.replace("Z", "+00:00"))
        except ValueError:
            kickoff = None
        if kickoff is not None:
            if kickoff.tzinfo is None:
                kickoff = kickoff.astimezone()
            return kickoff <= current_time

    try:
        match_date = date.fromisoformat(str(match.get("match_date") or ""))
    except ValueError:
        return False
    if match_date < current_time.date():
        return True
    if match_date > current_time.date():
        return False

    try:
        match_time = time.fromisoformat(str(match.get("match_time") or ""))
    except ValueError:
        return False
    return match_time <= current_time.timetz().replace(tzinfo=None)


def _history_sort_key(match: dict[str, Any]) -> tuple[str, str]:
    kickoff = str(match.get("kickoff_utc") or "")
    return (kickoff or str(match.get("match_date") or ""), str(match.get("match_time") or ""))


def _merge_match_history(
    history: list[dict[str, Any]],
    matches: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_identity = {_match_identity(match): match for match in history}
    for match in matches:
        by_identity.setdefault(_match_identity(match), match)
    ordered = sorted(by_identity.values(), key=_history_sort_key)
    return ordered[-_MATCH_HISTORY_LIMIT:]


def _write_match_file(path: Path, matches: list[dict[str, Any]]) -> None:
    temporary_path = None
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".csv",
            prefix=f"{path.stem}-",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            pd.DataFrame(matches).to_csv(temporary_file, index=False)
        os.replace(temporary_path, path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _archive_expired_results() -> None:
    saved_matches = _read_match_file(_results_path)
    expired = [match for match in saved_matches if _is_past_proposal(match)]
    if not expired:
        return

    history_path = _history_path()
    history = _read_match_file(history_path)
    known_matches = {_match_identity(match) for match in history}
    new_matches = [
        match for match in expired
        if _match_identity(match) not in known_matches
    ]
    if new_matches:
        _write_match_file(history_path, _merge_match_history(history, new_matches))


def _scoreboard_group_key(match: dict[str, Any]) -> tuple[str, str] | None:
    league_id = str(match.get("league_id") or "").strip()
    if not re.fullmatch(r"[a-z0-9_]+(?:\.[a-z0-9_]+)*", league_id):
        return None

    kickoff_text = str(match.get("kickoff_utc") or "").strip()
    if kickoff_text:
        try:
            kickoff = datetime.fromisoformat(kickoff_text.replace("Z", "+00:00"))
        except ValueError:
            kickoff = None
        if kickoff is not None:
            if kickoff.tzinfo is None:
                kickoff = kickoff.replace(tzinfo=timezone.utc)
            return league_id, kickoff.astimezone(timezone.utc).date().isoformat()

    try:
        match_date = date.fromisoformat(str(match.get("match_date") or ""))
    except ValueError:
        return None
    return league_id, match_date.isoformat()


def _parse_espn_result(event: dict[str, Any]) -> dict[str, Any] | None:
    match_id = str(event.get("id") or "").strip()
    if not match_id:
        return None

    competitions = event.get("competitions") or []
    competition = competitions[0] if competitions else {}
    status = (event.get("status") or {}).get("type") or (
        competition.get("status") or {}
    ).get("type") or {}
    status_name = str(status.get("name") or "").upper()
    competitors = competition.get("competitors") or []
    home = next(
        (team for team in competitors if team.get("homeAway") == "home"),
        None,
    )
    away = next(
        (team for team in competitors if team.get("homeAway") == "away"),
        None,
    )

    if "POSTPON" in status_name:
        return {"match_id": match_id, "result_status": "POSTPONED"}
    if "CANCEL" in status_name:
        return {"match_id": match_id, "result_status": "CANCELLED"}
    if status.get("state") == "in":
        return {"match_id": match_id, "result_status": "IN_PROGRESS"}

    if status.get("completed") is True and home and away:
        try:
            home_score = float(home.get("score"))
            away_score = float(away.get("score"))
        except (TypeError, ValueError):
            home_score = away_score = float("nan")
        if math.isfinite(home_score) and math.isfinite(away_score):
            return {
                "match_id": match_id,
                "result_status": "FINAL",
                "home_score": int(home_score) if home_score.is_integer() else home_score,
                "away_score": int(away_score) if away_score.is_integer() else away_score,
            }

    return {"match_id": match_id, "result_status": "AWAITING_RESULT"}


def _normalized_match_name(value: Any) -> str:
    decomposed = unicodedata.normalize("NFKD", str(value or "")).casefold()
    return "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character) and character.isalnum()
    )


@lru_cache(maxsize=1)
def _espn_league_ids_by_name() -> dict[str, str]:
    scraper = ESPNSoccerScraper()
    try:
        league_ids: dict[str, set[str]] = {}
        for league_name, schedule_url in scraper.league_urls.items():
            key = _normalized_match_name(league_name)
            league_ids.setdefault(key, set()).add(schedule_url.rsplit("/league/", 1)[-1])
        return {
            league_name: next(iter(ids))
            for league_name, ids in league_ids.items()
            if len(ids) == 1
        }
    finally:
        scraper.session.close()


def _fetch_espn_scoreboard(
    league_id: str,
    match_date: str,
) -> tuple[list[dict[str, Any]], str | None]:
    url = (
        "https://site.api.espn.com/apis/site/v2/sports/soccer/"
        f"{league_id}/scoreboard"
    )
    try:
        attempt = 0
        while True:
            try:
                response = requests.get(
                    url,
                    params={"dates": match_date.replace("-", ""), "limit": 100},
                    timeout=(5, 10),
                )
                break
            except (requests.ConnectionError, requests.Timeout) as exc:
                attempt += 1
                if attempt >= _ESPN_SCOREBOARD_MAX_ATTEMPTS:
                    raise
                delay = 2 ** (attempt - 1)
                logging.warning(
                    "ESPN scoreboard request failed for %s on %s; "
                    "retry %s/%s in %s seconds: %s",
                    league_id,
                    match_date,
                    attempt,
                    _ESPN_SCOREBOARD_MAX_ATTEMPTS - 1,
                    delay,
                    exc,
                )
                time_module.sleep(delay)
        response.raise_for_status()
        events = response.json().get("events") or []
        return [event for event in events if isinstance(event, dict)], None
    except (requests.RequestException, ValueError, TypeError, AttributeError) as exc:
        logging.exception(
            "Could not retrieve ESPN scoreboard for %s on %s",
            league_id,
            match_date,
        )
        return [], str(exc)


def _resolve_archived_match(
    match: dict[str, Any],
    league_id: str,
    match_date: str,
    checked_at: str,
    events: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, str | None]:
    home_name = _normalized_match_name(match.get("home_team"))
    away_name = _normalized_match_name(match.get("away_team"))
    if not home_name or not away_name or home_name == away_name:
        return None, "Noms d’équipes incomplets ou invalides."

    requested_match_id = str(match.get("match_id") or "").strip()
    candidates: dict[str, dict[str, Any]] = {}
    for event in events:
        event_id = str(event.get("id") or "").strip()
        if not event_id or (requested_match_id and event_id != requested_match_id):
            continue

        competitions = event.get("competitions") or []
        competition = competitions[0] if competitions else {}
        competitors = competition.get("competitors") or []
        home = next(
            (team for team in competitors if team.get("homeAway") == "home"),
            None,
        )
        away = next(
            (team for team in competitors if team.get("homeAway") == "away"),
            None,
        )
        if not home or not away:
            continue

        if (
            _normalized_match_name(
                ((home.get("team") or {}).get("displayName"))
                or ((home.get("team") or {}).get("name"))
            ) == home_name
            and _normalized_match_name(
                ((away.get("team") or {}).get("displayName"))
                or ((away.get("team") or {}).get("name"))
            ) == away_name
        ):
            candidates[event_id] = event

    if len(candidates) != 1:
        if candidates:
            return None, "Plusieurs matchs ESPN correspondent ; aucun identifiant n’a été associé."
        return None, "Aucun match ESPN ne correspond exactement à la compétition, la date et aux équipes."

    event = next(iter(candidates.values()))
    result = _parse_espn_result(event)
    if result is None:
        return None, "Le match ESPN trouvé ne possède pas d’identifiant exploitable."

    competition = (event.get("competitions") or [{}])[0]
    competitors = competition.get("competitors") or []
    home = next(team for team in competitors if team.get("homeAway") == "home")
    away = next(team for team in competitors if team.get("homeAway") == "away")
    update = {
        **result,
        "league_id": league_id,
        "result_checked_at": checked_at,
        "result_sync_error": None,
    }
    for field, team in (("home_team_id", home), ("away_team_id", away)):
        team_id = str((team.get("team") or {}).get("id") or "").strip()
        if team_id:
            update[field] = team_id
    kickoff_utc = str(event.get("date") or "").strip()
    if kickoff_utc:
        update["kickoff_utc"] = kickoff_utc
    return update, None


def _sync_archived_match_results(
    history: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    now = datetime.now(timezone.utc)
    checked_at = now.isoformat(timespec="seconds")
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    updates: list[dict[str, Any]] = []
    backfill_updates: dict[str, dict[str, Any]] = {}
    backfill_rows: list[tuple[str, dict[str, Any], str, str]] = []
    league_ids_by_name: dict[str, str] | None = None

    for match in history:
        previous_check = str(match.get("result_checked_at") or "").strip()
        if previous_check:
            try:
                checked = datetime.fromisoformat(previous_check.replace("Z", "+00:00"))
            except ValueError:
                checked = None
            if checked is not None:
                if checked.tzinfo is None:
                    checked = checked.replace(tzinfo=timezone.utc)
                retry_interval = (
                    _RESULT_ERROR_RETRY_INTERVAL
                    if match.get("result_sync_error")
                    else _RESULT_RETRY_INTERVAL
                )
                if now - checked.astimezone(timezone.utc) < retry_interval:
                    continue

        match_id = str(match.get("match_id") or "").strip()
        league_id = str(match.get("league_id") or "").strip()
        if not re.fullmatch(r"[a-z0-9_]+(?:\.[a-z0-9_]+)*", league_id):
            if league_ids_by_name is None:
                league_ids_by_name = _espn_league_ids_by_name()
            league_id = league_ids_by_name.get(
                _normalized_match_name(match.get("league")),
                "",
            )

        match_with_league_id = {**match, "league_id": league_id}
        scoreboard_key = _scoreboard_group_key(match_with_league_id)
        if not match_id or not league_id or scoreboard_key is None:
            if (
                match.get("home_score") is not None
                and match.get("away_score") is not None
            ):
                continue
            identity = _match_identity(match)
            if not league_id:
                backfill_updates[identity] = {
                    "result_status": "AWAITING_RESULT",
                    "result_checked_at": checked_at,
                    "result_sync_error": "Compétition absente du catalogue ESPN.",
                }
                continue
            if scoreboard_key is None:
                backfill_updates[identity] = {
                    "league_id": league_id,
                    "result_status": "AWAITING_RESULT",
                    "result_checked_at": checked_at,
                    "result_sync_error": "Date de match invalide pour la recherche ESPN.",
                }
                continue

            backfill_rows.append((identity, match, league_id, scoreboard_key[1]))
            continue

        if str(match.get("result_status") or "").upper() in _TERMINAL_RESULT_STATUSES:
            continue
        groups.setdefault(scoreboard_key, []).append(match)

    backfill_keys = list(dict.fromkeys(
        (league_id, match_date)
        for _, _, league_id, match_date in backfill_rows
    ))
    selected_backfill_keys = backfill_keys[:_MAX_RESULT_SCOREBOARD_REQUESTS]
    backfill_scoreboards: dict[
        tuple[str, str],
        tuple[list[dict[str, Any]], str | None],
    ] = {}

    def fetch_backfill_group(
        key: tuple[str, str],
    ) -> tuple[tuple[str, str], tuple[list[dict[str, Any]], str | None]]:
        league_id, match_date = key
        return key, _fetch_espn_scoreboard(league_id, match_date)

    with ThreadPoolExecutor(max_workers=6) as executor:
        for key, scoreboard in executor.map(fetch_backfill_group, selected_backfill_keys):
            backfill_scoreboards[key] = scoreboard

    for identity, match, league_id, match_date in backfill_rows:
        key = (league_id, match_date)
        scoreboard = backfill_scoreboards.get(key)
        if scoreboard is None:
            continue
        events, fetch_error = scoreboard
        if fetch_error:
            backfill_updates[identity] = {
                "league_id": league_id,
                "result_status": "AWAITING_RESULT",
                "result_checked_at": checked_at,
                "result_sync_error": f"Recherche ESPN impossible : {fetch_error}",
            }
            continue

        resolved, resolution_error = _resolve_archived_match(
            match,
            league_id,
            match_date,
            checked_at,
            events,
        )
        if resolved is not None:
            backfill_updates[identity] = resolved
        else:
            backfill_updates[identity] = {
                "league_id": league_id,
                "result_status": "AWAITING_RESULT",
                "result_checked_at": checked_at,
                "result_sync_error": resolution_error,
            }

    ordered_groups = sorted(groups.items(), key=lambda item: item[0][1])
    cached_groups = [
        item for item in ordered_groups if item[0] in backfill_scoreboards
    ]
    uncached_groups = [
        item for item in ordered_groups if item[0] not in backfill_scoreboards
    ]
    remaining_requests = max(
        0,
        _MAX_RESULT_SCOREBOARD_REQUESTS - len(backfill_scoreboards),
    )
    selected_groups = cached_groups + uncached_groups[:remaining_requests]

    def fetch_group(
        item: tuple[tuple[str, str], list[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        (league_id, match_date), matches = item
        scoreboard = backfill_scoreboards.get((league_id, match_date))
        if scoreboard is None:
            scoreboard = _fetch_espn_scoreboard(league_id, match_date)
        events, fetch_error = scoreboard
        if fetch_error:
            return [
                {
                    "match_id": str(match["match_id"]),
                    "result_checked_at": checked_at,
                    "result_sync_error": fetch_error,
                }
                for match in matches
            ]

        try:
            events_by_id = {
                str(event.get("id") or ""): event
                for event in events
            }
            group_updates = []
            for match in matches:
                result = _parse_espn_result(
                    events_by_id.get(str(match.get("match_id") or ""), {})
                )
                group_updates.append({
                    "match_id": str(match["match_id"]),
                    **(result or {"result_status": "AWAITING_RESULT"}),
                    "result_checked_at": checked_at,
                    "result_sync_error": None,
                })
            return group_updates
        except (ValueError, TypeError, AttributeError) as exc:
            logging.exception("Could not parse ESPN scoreboard for %s on %s", league_id, match_date)
            return [
                {
                    "match_id": str(match["match_id"]),
                    "result_checked_at": checked_at,
                    "result_sync_error": str(exc),
                }
                for match in matches
            ]

    with ThreadPoolExecutor(max_workers=6) as executor:
        for group_updates in executor.map(fetch_group, selected_groups):
            updates.extend(group_updates)

    updates_by_id = {str(update["match_id"]): update for update in updates}
    updated_history = []
    for match in history:
        identity = _match_identity(match)
        backfill_update = backfill_updates.get(identity, {})
        match_id = str(backfill_update.get("match_id") or match.get("match_id") or "")
        updated_history.append({
            **match,
            **backfill_update,
            **updates_by_id.get(match_id, {}),
        })
    return updated_history, {
        "checked": len(updates) + len(backfill_updates),
        "failed": sum(bool(update.get("result_sync_error")) for update in updates)
        + sum(
            bool(update.get("result_sync_error"))
            for update in backfill_updates.values()
        ),
        "completed": sum(
            str(match.get("result_status") or "").upper() == "FINAL"
            for match in updated_history
        ),
        "pending": sum(
            str(match.get("result_status") or "").upper() not in _TERMINAL_RESULT_STATUSES
            for match in updated_history
        ),
    }


def _probability(match: dict[str, Any], key: str) -> float | None:
    value = match.get(key)
    if value is None or value == "":
        return None
    try:
        probability = float(value)
    except (TypeError, ValueError):
        return None
    return probability if 0 <= probability <= 1 else None


_MIN_LEAGUE_BASELINE_HISTORY = 20
_MIN_COMPETITION_REVIEW_SAMPLES = 30


def _metric_kickoff(match: dict[str, Any]) -> datetime | None:
    value = str(match.get("kickoff_utc") or "").strip()
    if not value:
        return None
    try:
        kickoff = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if kickoff.tzinfo is None:
        kickoff = kickoff.replace(tzinfo=timezone.utc)
    return kickoff.astimezone(timezone.utc)


def _competition_identity(match: dict[str, Any]) -> tuple[str, str, str]:
    league_id = str(match.get("league_id") or "").strip()
    league_name = str(match.get("league") or league_id).strip() or "Compétition inconnue"
    key = league_id or (
        f"name:{league_name.casefold()}"
        if league_name != "Compétition inconnue"
        else ""
    )
    return key, league_id, league_name


def _league_average_probabilities(
    home_goals: float,
    away_goals: float,
) -> dict[str, float]:
    expected_home = max(0.2, min(home_goals, 4.5))
    expected_away = max(0.2, min(away_goals, 4.5))

    def distribution(expected: float) -> list[float]:
        probabilities = [math.exp(-expected)]
        cumulative = probabilities[0]
        for goals in range(1, 33):
            if cumulative >= 1 - 1e-12:
                break
            probability = probabilities[-1] * expected / goals
            probabilities.append(probability)
            cumulative += probability
        return probabilities

    home_distribution = distribution(expected_home)
    away_distribution = distribution(expected_away)
    outcomes = [0.0, 0.0, 0.0]
    for home_score, home_probability in enumerate(home_distribution):
        for away_score, away_probability in enumerate(away_distribution):
            index = (
                0 if home_score > away_score
                else 1 if home_score == away_score
                else 2
            )
            outcomes[index] += home_probability * away_probability
    outcome_total = sum(outcomes)
    expected_total = expected_home + expected_away
    probability_zero = math.exp(-expected_total)
    probability_one = probability_zero * expected_total
    probability_two = probability_one * expected_total / 2
    return {
        "prob_home_win": outcomes[0] / outcome_total,
        "prob_draw": outcomes[1] / outcome_total,
        "prob_away_win": outcomes[2] / outcome_total,
        "prob_over_2_5": max(
            0.0,
            min(1.0, 1 - probability_zero - probability_one - probability_two),
        ),
        "prob_btts": (
            (1 - math.exp(-expected_home))
            * (1 - math.exp(-expected_away))
        ),
        "home_goals": home_goals,
        "away_goals": away_goals,
    }


def _add_league_average_baselines(
    completed: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    ordered = [
        {
            **match,
            "_metrics_kickoff": _metric_kickoff(match),
            "_league_average_baseline": None,
        }
        for match in completed
    ]
    ordered.sort(
        key=lambda match: (
            match["_metrics_kickoff"] is None,
            match["_metrics_kickoff"] or datetime.max.replace(tzinfo=timezone.utc),
            str(match.get("match_id") or ""),
        )
    )
    history_by_league: dict[str, dict[str, float]] = {}
    offset = 0
    while offset < len(ordered):
        kickoff = ordered[offset]["_metrics_kickoff"]
        if kickoff is None:
            break
        group_end = offset + 1
        while (
            group_end < len(ordered)
            and ordered[group_end]["_metrics_kickoff"] == kickoff
        ):
            group_end += 1
        same_kickoff = ordered[offset:group_end]

        for match in same_kickoff:
            key, _, _ = _competition_identity(match)
            previous = history_by_league.get(key)
            if key and previous and previous["count"] >= _MIN_LEAGUE_BASELINE_HISTORY:
                match["_league_average_baseline"] = _league_average_probabilities(
                    previous["home_goals"] / previous["count"],
                    previous["away_goals"] / previous["count"],
                )

        for match in same_kickoff:
            key, _, _ = _competition_identity(match)
            if not key:
                continue
            previous = history_by_league.setdefault(
                key,
                {"count": 0.0, "home_goals": 0.0, "away_goals": 0.0},
            )
            previous["count"] += 1
            previous["home_goals"] += match["home_score"]
            previous["away_goals"] += match["away_score"]
        offset = group_end
    return ordered


def _comparison_metric_summary(
    matches: list[dict[str, Any]],
) -> dict[str, float | int | None]:
    count = len(matches)
    if not count:
        return {
            "brier_1x2": None,
            "log_loss_1x2": None,
            "brier_over_2_5": None,
            "brier_btts": None,
            "brier_1x2_count": 0,
            "log_loss_1x2_count": 0,
            "brier_over_2_5_count": 0,
            "brier_btts_count": 0,
        }

    brier_1x2 = 0.0
    log_loss_1x2 = 0.0
    brier_over = 0.0
    brier_btts = 0.0
    for match in matches:
        home_win = float(match["home_score"] > match["away_score"])
        draw = float(match["home_score"] == match["away_score"])
        away_win = float(match["home_score"] < match["away_score"])
        probabilities = (
            float(_probability(match, "prob_home_win")),
            float(_probability(match, "prob_draw")),
            float(_probability(match, "prob_away_win")),
        )
        brier_1x2 += sum(
            (probability - actual) ** 2
            for probability, actual in zip(probabilities, (home_win, draw, away_win))
        )
        target_probability = (
            probabilities[0] if home_win
            else probabilities[1] if draw
            else probabilities[2]
        )
        log_loss_1x2 -= math.log(max(target_probability, 1e-15))
        brier_over += (
            float(_probability(match, "prob_over_2_5"))
            - float(match["home_score"] + match["away_score"] > 2.5)
        ) ** 2
        brier_btts += (
            float(_probability(match, "prob_btts"))
            - float(match["home_score"] > 0 and match["away_score"] > 0)
        ) ** 2
    return {
        "brier_1x2": brier_1x2 / count,
        "log_loss_1x2": log_loss_1x2 / count,
        "brier_over_2_5": brier_over / count,
        "brier_btts": brier_btts / count,
        "brier_1x2_count": count,
        "log_loss_1x2_count": count,
        "brier_over_2_5_count": count,
        "brier_btts_count": count,
    }


def _calculate_prediction_metrics(history: list[dict[str, Any]]) -> dict[str, Any]:
    completed = []
    for match in history:
        if str(match.get("result_status") or "").upper() != "FINAL":
            continue
        try:
            home_score = float(match.get("home_score"))
            away_score = float(match.get("away_score"))
        except (TypeError, ValueError):
            continue
        if math.isfinite(home_score) and math.isfinite(away_score):
            completed.append({**match, "home_score": home_score, "away_score": away_score})
    completed_with_baselines = _add_league_average_baselines(completed)

    grouped: dict[str, list[dict[str, Any]]] = {}
    for match in completed_with_baselines:
        version = str(match.get("model_version") or "Modèle non renseigné")
        grouped.setdefault(version, []).append(match)

    models = []
    for version, matches in sorted(
        grouped.items(),
        key=lambda item: max(
            (
                match["_metrics_kickoff"]
                for match in item[1]
                if match["_metrics_kickoff"] is not None
            ),
            default=datetime.min.replace(tzinfo=timezone.utc),
        ),
        reverse=True,
    ):
        one_x_two = [
            match for match in matches
            if all(_probability(match, key) is not None for key in (
                "prob_home_win", "prob_draw", "prob_away_win",
            ))
        ]
        over_matches = [
            match for match in matches
            if _probability(match, "prob_over_2_5") is not None
        ]
        btts_matches = [
            match for match in matches
            if _probability(match, "prob_btts") is not None
        ]
        bins = [
            {"lower": index / 10, "upper": (index + 1) / 10, "predicted": [], "observed": []}
            for index in range(10)
        ]

        for match in over_matches:
            probability = _probability(match, "prob_over_2_5")
            bucket = min(int(probability * 10), 9)
            bins[bucket]["predicted"].append(probability)
            bins[bucket]["observed"].append(
                float(match["home_score"] + match["away_score"] > 2.5)
            )

        models.append({
            "model_version": version,
            "completed_count": len(matches),
            "brier_1x2_count": len(one_x_two),
            "log_loss_1x2_count": len(one_x_two),
            "brier_over_2_5_count": len(over_matches),
            "brier_btts_count": len(btts_matches),
            "brier_1x2": (
                sum(
                    (float(_probability(match, "prob_home_win")) -
                     float(match["home_score"] > match["away_score"])) ** 2 +
                    (float(_probability(match, "prob_draw")) -
                     float(match["home_score"] == match["away_score"])) ** 2 +
                    (float(_probability(match, "prob_away_win")) -
                     float(match["home_score"] < match["away_score"])) ** 2
                    for match in one_x_two
                ) / len(one_x_two)
                if one_x_two else None
            ),
            "log_loss_1x2": (
                sum(
                    -math.log(max(
                        float(_probability(
                            match,
                            "prob_home_win" if match["home_score"] > match["away_score"]
                            else "prob_draw" if match["home_score"] == match["away_score"]
                            else "prob_away_win",
                        )),
                        1e-15,
                    ))
                    for match in one_x_two
                ) / len(one_x_two)
                if one_x_two else None
            ),
            "brier_over_2_5": (
                sum(
                    (float(_probability(match, "prob_over_2_5")) -
                     float(match["home_score"] + match["away_score"] > 2.5)) ** 2
                    for match in over_matches
                ) / len(over_matches)
                if over_matches else None
            ),
            "brier_btts": (
                sum(
                    (float(_probability(match, "prob_btts")) -
                     float(match["home_score"] > 0 and match["away_score"] > 0)) ** 2
                    for match in btts_matches
                ) / len(btts_matches)
                if btts_matches else None
            ),
            "calibration_over_2_5": [
                {
                    "lower": bucket["lower"],
                    "upper": bucket["upper"],
                    "count": len(bucket["predicted"]),
                    "mean_predicted": sum(bucket["predicted"]) / len(bucket["predicted"]),
                    "observed_rate": sum(bucket["observed"]) / len(bucket["observed"]),
                }
                for bucket in bins if bucket["predicted"]
            ],
        })

    competition_groups: dict[tuple[str, str], dict[str, Any]] = {}
    for match in completed_with_baselines:
        version = str(match.get("model_version") or "Modèle non renseigné")
        key, league_id, league_name = _competition_identity(match)
        if not key:
            continue
        group = competition_groups.setdefault(
            (version, key),
            {
                "model_version": version,
                "league_id": league_id,
                "league": league_name,
                "matches": [],
            },
        )
        group["matches"].append(match)

    competition_metrics = []
    for group in competition_groups.values():
        comparison_matches = [
            match
            for match in group["matches"]
            if match["_league_average_baseline"] is not None
            and all(
                _probability(match, field) is not None
                for field in (
                    "prob_home_win",
                    "prob_draw",
                    "prob_away_win",
                    "prob_over_2_5",
                    "prob_btts",
                )
            )
        ]
        baseline_matches = [
            {**match, **match["_league_average_baseline"]}
            for match in comparison_matches
        ]
        average_home_goals = (
            sum(match["_league_average_baseline"]["home_goals"] for match in comparison_matches)
            / len(comparison_matches)
            if comparison_matches else None
        )
        average_away_goals = (
            sum(match["_league_average_baseline"]["away_goals"] for match in comparison_matches)
            / len(comparison_matches)
            if comparison_matches else None
        )
        competition_metrics.append({
            "model_version": group["model_version"],
            "league_id": group["league_id"],
            "league": group["league"],
            "completed_count": len(group["matches"]),
            "comparison_count": len(comparison_matches),
            "minimum_history_matches": _MIN_LEAGUE_BASELINE_HISTORY,
            "minimum_review_samples": _MIN_COMPETITION_REVIEW_SAMPLES,
            "model": _comparison_metric_summary(comparison_matches),
            "league_average": {
                **_comparison_metric_summary(baseline_matches),
                "average_home_goals": average_home_goals,
                "average_away_goals": average_away_goals,
            },
        })

    return {
        "completed_count": len(completed),
        "models": models,
        "competition_metrics": competition_metrics,
    }


def _read_upcoming_results() -> list[dict[str, Any]]:
    return PlayedMatchesFilter().filter_out_played_matches(
        _read_match_file(_results_path)
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/matches")
def get_matches() -> dict[str, Any]:
    matches = _read_upcoming_results()
    last_updated = None
    if _results_path.exists():
        last_updated = datetime.fromtimestamp(_results_path.stat().st_mtime).isoformat(timespec="seconds")
    return {"matches": matches, "count": len(matches), "last_updated": last_updated}


@app.get("/api/matches/history")
def get_match_history() -> dict[str, Any]:
    with _refresh_lock:
        _archive_expired_results()
        history_path = _history_path()
        matches = _read_match_file(history_path)
        matches, result_sync = _sync_archived_match_results(matches)
        if result_sync["checked"]:
            _write_match_file(history_path, matches)
        matches.sort(key=_history_sort_key, reverse=True)
        last_updated = None
        if history_path.exists():
            last_updated = datetime.fromtimestamp(
                history_path.stat().st_mtime
            ).isoformat(timespec="seconds")
    return {
        "matches": matches,
        "count": len(matches),
        "last_updated": last_updated,
        "metrics": _calculate_prediction_metrics(matches),
        "result_sync": result_sync,
    }


@app.get("/api/matches/{match_id}/stats")
def get_match_player_stats(match_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"\d{1,20}", match_id):
        raise HTTPException(status_code=400, detail="Identifiant ESPN invalide.")

    matches = _read_match_file(_results_path) + _read_match_file(_history_path())
    match = next(
        (
            item for item in matches
            if str(item.get("match_id") or "").strip() == match_id
        ),
        None,
    )
    if match is None:
        raise HTTPException(status_code=404, detail="Match absent des données enregistrées.")

    now = datetime.now(timezone.utc)
    league_id = str(match.get("league_id") or "")
    if not re.fullmatch(r"[a-z0-9]+(?:\.[a-z0-9]+)*", league_id):
        raise HTTPException(status_code=422, detail="Compétition ESPN invalide pour cette rencontre.")
    try:
        kickoff = datetime.fromisoformat(
            str(match.get("kickoff_utc") or "").replace("Z", "+00:00")
        )
        if kickoff.tzinfo is None:
            kickoff = kickoff.replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Date de rencontre ESPN invalide.") from exc

    mode = "season" if kickoff > now else "match"
    with _player_stats_lock:
        cached = _player_stats_cache.get(match_id)
        if cached and cached[0] > now and cached[1].get("mode") == mode:
            return cached[1]

    base_url = "https://site.api.espn.com/apis/site/v2/sports/soccer"
    try:
        if mode == "season":
            home_team_id = str(match.get("home_team_id") or "")
            away_team_id = str(match.get("away_team_id") or "")
            if not re.fullmatch(r"\d+", home_team_id) or not re.fullmatch(r"\d+", away_team_id):
                raise HTTPException(
                    status_code=422,
                    detail="Identifiants des équipes ESPN indisponibles.",
                )

            def fetch_roster(team_id: str) -> dict[str, Any]:
                response = requests.get(
                    f"{base_url}/{league_id}/teams/{team_id}/roster",
                    timeout=10,
                )
                response.raise_for_status()
                return response.json()

            with ThreadPoolExecutor(max_workers=2) as executor:
                home_roster, away_roster = executor.map(
                    fetch_roster,
                    (home_team_id, away_team_id),
                )
            stats = {
                "mode": "season",
                "home_team": parse_season_roster(
                    home_roster,
                    home_team_id,
                    str(match.get("home_team") or ""),
                ),
                "away_team": parse_season_roster(
                    away_roster,
                    away_team_id,
                    str(match.get("away_team") or ""),
                ),
            }
        else:
            response = requests.get(
                f"{base_url}/{league_id}/summary",
                params={"event": match_id},
                timeout=10,
            )
            response.raise_for_status()
            stats = {
                "mode": "match",
                **parse_completed_match_stats(response.json()),
            }
    except HTTPException:
        raise
    except (requests.RequestException, ValueError, TypeError) as exc:
        logging.exception("Could not load ESPN player statistics for %s", match_id)
        raise HTTPException(
            status_code=502,
            detail="Impossible de récupérer les statistiques ESPN des joueurs.",
        ) from exc

    result = {
        **stats,
        "source": "ESPN",
        "fetched_at": now.isoformat(timespec="seconds"),
    }
    with _player_stats_lock:
        _player_stats_cache[match_id] = (
            now + timedelta(hours=6),
            result,
        )
    return result


@app.post("/api/matches/refresh")
def refresh_matches(match_date: str | None = None) -> dict[str, Any]:
    if match_date is not None:
        try:
            parsed_date = date.fromisoformat(match_date)
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail="La date doit être au format AAAA-MM-JJ.",
            ) from exc
        if parsed_date.isoformat() != match_date:
            raise HTTPException(
                status_code=400,
                detail="La date doit être au format AAAA-MM-JJ.",
            )

    if not _refresh_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Une actualisation des matchs est déjà en cours.")

    try:
        if match_date is None:
            _archive_expired_results()
        provider = RealDataProvider()
        matches = (
            provider.expand_matches(1000, match_date=match_date)
            if match_date is not None
            else provider.expand_matches(100)
        )
        upcoming_matches = PlayedMatchesFilter().filter_out_played_matches(matches)
        if not upcoming_matches:
            if match_date is not None:
                return {
                    "matches": [],
                    "count": 0,
                    "last_updated": datetime.now().isoformat(timespec="seconds"),
                }
            raise HTTPException(
                status_code=503,
                detail="Aucun match à venir n’a été trouvé. Réessayez plus tard.",
            )

        try:
            model = load_trained_model()
        except (OSError, ValueError) as exc:
            logging.exception("The trained ESPN model is missing or invalid")
            raise HTTPException(
                status_code=503,
                detail="Le modèle ESPN n’est pas disponible. Exécutez scripts\\train_espn_model.py.",
            ) from exc

        results = [analyze_espn_fixture(match, model) for match in upcoming_matches]
        results = PlayedMatchesFilter().filter_out_played_matches(results)
        if not results:
            if match_date is not None:
                return {
                    "matches": [],
                    "count": 0,
                    "last_updated": datetime.now().isoformat(timespec="seconds"),
                }
            raise HTTPException(
                status_code=503,
                detail="Les matchs ont été récupérés, mais aucune analyse n’a pu être produite.",
            )

        if match_date is None:
            _write_match_file(_results_path, results)
            logging.info("Saved %s upcoming web analyses to %s", len(results), _results_path)

        return {
            "matches": results,
            "count": len(results),
            "last_updated": datetime.now().isoformat(timespec="seconds"),
        }
    except HTTPException:
        raise
    except Exception as exc:
        logging.exception("Match refresh failed")
        raise HTTPException(
            status_code=502,
            detail="Impossible de récupérer ou d’analyser les matchs. Vérifiez la connexion puis réessayez.",
        ) from exc
    finally:
        _refresh_lock.release()
