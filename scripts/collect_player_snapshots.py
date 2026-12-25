"""Collect pre-match ESPN player snapshots and evaluate an offline candidate model."""

from __future__ import annotations

import argparse
import bisect
import json
import logging
import math
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import requests
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.espn_model import analyze_espn_fixture, load_trained_model  # noqa: E402
from modules.player_stats import parse_season_roster  # noqa: E402
from scripts.train_espn_model import (  # noqa: E402
    _event_to_match,
    _fetch_scoreboard,
    _read_catalog,
)


SNAPSHOT_ROOT = ROOT / "data" / "espn_history" / "player_snapshots"
REPORT_PATH = ROOT / "frontend" / "public" / "player-model-validation.json"
SNAPSHOT_HORIZON = timedelta(hours=48)
PLAYER_METRICS = (
    "appearances",
    "substitute_appearances",
    "goals",
    "assists",
    "shots",
    "shots_on_target",
    "fouls_committed",
    "fouls_suffered",
    "yellow_cards",
    "red_cards",
    "saves",
    "goals_conceded",
)
MIN_TRAINING_MATCHES = 300
MIN_HOLDOUT_MATCHES = 100
MAX_WORKERS = 6
FINAL_STATUSES = {
    "STATUS_AFTER_EXTRA_TIME",
    "STATUS_AFTER_PENALTIES",
    "STATUS_FINAL",
    "STATUS_FULL_TIME",
}
NON_FINAL_STATUSES = {"STATUS_CANCELLED", "STATUS_POSTPONED"}
ESPN_BASE_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer"


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


def _event_fixture(event: dict[str, Any], league_id: str) -> dict[str, Any] | None:
    event_id = str(event.get("id") or "").strip()
    kickoff = _parse_datetime(event.get("date"))
    competition = (event.get("competitions") or [{}])[0]
    competitors = competition.get("competitors") or []
    home = next((item for item in competitors if item.get("homeAway") == "home"), None)
    away = next((item for item in competitors if item.get("homeAway") == "away"), None)
    if not event_id.isdigit() or kickoff is None or home is None or away is None:
        return None

    home_team = home.get("team") or {}
    away_team = away.get("team") or {}
    home_id = str(home_team.get("id") or "")
    away_id = str(away_team.get("id") or "")
    if not home_id.isdigit() or not away_id.isdigit():
        return None

    try:
        season_year = int((event.get("season") or {}).get("year"))
    except (TypeError, ValueError):
        return None
    return {
        "match_id": event_id,
        "league_id": league_id,
        "season_year": season_year,
        "kickoff_utc": kickoff.isoformat(timespec="seconds"),
        "match_date": kickoff.date().isoformat(),
        "match_time": kickoff.strftime("%H:%M"),
        "home_team_id": home_id,
        "away_team_id": away_id,
        "home_team": str(home_team.get("displayName") or "").strip(),
        "away_team": str(away_team.get("displayName") or "").strip(),
    }


def _completed_score(event: dict[str, Any]) -> tuple[str, int | None, int | None]:
    status = event.get("status", {}).get("type", {})
    status_name = str(status.get("name") or "").upper()
    if status_name in NON_FINAL_STATUSES:
        return status_name.removeprefix("STATUS_"), None, None
    if not status.get("completed") and status_name not in FINAL_STATUSES:
        return "UPCOMING", None, None

    competitors = (event.get("competitions") or [{}])[0].get("competitors") or []
    home = next((item for item in competitors if item.get("homeAway") == "home"), None)
    away = next((item for item in competitors if item.get("homeAway") == "away"), None)
    if home is None or away is None:
        return "AWAITING_RESULT", None, None
    try:
        home_score = int(home["score"])
        away_score = int(away["score"])
    except (KeyError, TypeError, ValueError):
        return "AWAITING_RESULT", None, None
    if min(home_score, away_score) < 0:
        return "AWAITING_RESULT", None, None
    return "FINAL", home_score, away_score


def _collect_scoreboards(
    league_ids: list[str],
    calendar_years: list[int],
    max_workers: int = MAX_WORKERS,
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    scoreboards: dict[str, list[dict[str, Any]]] = defaultdict(list)
    errors = []
    jobs = [(league_id, year) for league_id in league_ids for year in calendar_years]
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(_fetch_scoreboard, league_id, year, False): (league_id, year)
            for league_id, year in jobs
        }
        for future in as_completed(futures):
            league_id, year = futures[future]
            result_league, result_year, events, error = future.result()
            if error:
                errors.append({
                    "league_id": result_league,
                    "calendar_year": result_year,
                    "error": error,
                })
                continue
            scoreboards[league_id].extend(events)
    return scoreboards, errors


def _team_match_times(
    scoreboards: dict[str, list[dict[str, Any]]],
) -> dict[tuple[str, int, str], list[float]]:
    times: dict[tuple[str, int, str], list[float]] = defaultdict(list)
    for league_id, events in scoreboards.items():
        for event in events:
            match = _event_to_match(event, league_id)
            if match is None:
                continue
            kickoff = _parse_datetime(match.get("kickoff"))
            if kickoff is None:
                continue
            timestamp = kickoff.timestamp()
            season_year = int(match["season_year"])
            for team_id in (match["home_team_id"], match["away_team_id"]):
                if team_id:
                    times[(league_id, season_year, team_id)].append(timestamp)
    for values in times.values():
        values.sort()
    return times


def _team_player_features(
    team: dict[str, Any],
    team_matches: int,
) -> dict[str, float | None]:
    players = [
        player for player in team.get("players", [])
        if (player.get("stats") or {}).get("appearances", 0) not in (None, 0)
    ]
    divisor = max(team_matches, 1)
    features: dict[str, float | None] = {
        "roster_players": float(len(team.get("players", []))),
        "players_used": float(len(players)),
        "team_matches": float(team_matches),
    }
    for metric in PLAYER_METRICS:
        values = [
            player["stats"].get(metric)
            for player in players
            if player.get("stats", {}).get(metric) is not None
        ]
        features[f"{metric}_per_team_match"] = (
            sum(float(value) for value in values) / divisor if values else None
        )
        features[f"{metric}_coverage"] = (
            len(values) / len(players) if players else 0.0
        )
    return features


def _load_snapshots() -> dict[str, dict[str, Any]]:
    SNAPSHOT_ROOT.mkdir(parents=True, exist_ok=True)
    snapshots = {}
    for path in SNAPSHOT_ROOT.glob("*.json"):
        try:
            snapshot = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Invalid player snapshot file: {path}") from exc
        match_id = str(snapshot.get("match_id") or "")
        if not match_id.isdigit() or path.stem != match_id:
            raise RuntimeError(f"Player snapshot identity does not match its file: {path}")
        snapshots[match_id] = snapshot
    return snapshots


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".tmp",
            prefix="player-snapshot-",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(payload, temporary_file, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        temporary_path.replace(path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _fetch_roster(league_id: str, team_id: str) -> dict[str, Any]:
    response = requests.get(
        f"{ESPN_BASE_URL}/{league_id}/teams/{team_id}/roster",
        headers={"User-Agent": "StrickAnalysis/1.0 (pre-match player snapshots)"},
        timeout=(5, 20),
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("ESPN returned an invalid roster payload.")
    return payload


def _retrieve_team_rosters(
    teams: dict[tuple[str, str], str],
    max_workers: int = MAX_WORKERS,
) -> tuple[dict[tuple[str, str], dict[str, Any]], list[dict[str, str]]]:
    rosters = {}
    errors = []

    def fetch(item: tuple[tuple[str, str], str]) -> tuple[tuple[str, str], dict[str, Any]]:
        (league_id, team_id), team_name = item
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                payload = _fetch_roster(league_id, team_id)
                return (league_id, team_id), parse_season_roster(payload, team_id, team_name)
            except (requests.RequestException, ValueError, TypeError) as exc:
                last_error = exc
                if attempt < 2:
                    import time

                    time.sleep(2**attempt)
        raise RuntimeError(f"{league_id}/{team_id}: {last_error}") from last_error

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(fetch, item): item[0] for item in teams.items()}
        for future in as_completed(futures):
            key = futures[future]
            try:
                roster_key, roster = future.result()
                rosters[roster_key] = roster
            except RuntimeError as exc:
                errors.append({"league_id": key[0], "team_id": key[1], "error": str(exc)})
    return rosters, errors


def _collect_snapshots(
    now: datetime,
    horizon: timedelta,
    max_matches: int | None = None,
) -> tuple[int, int, int, int, list[dict[str, Any]], dict[str, dict[str, Any]]]:
    league_ids = _read_catalog()
    end = now + horizon
    years = list(range(now.year - 1, end.year + 1))
    scoreboards, scoreboard_errors = _collect_scoreboards(league_ids, years)
    snapshots = _load_snapshots()
    events_by_id = {
        str(event.get("id") or ""): event
        for events in scoreboards.values()
        for event in events
        if str(event.get("id") or "").isdigit()
    }

    completed_updates = 0
    for match_id, snapshot in snapshots.items():
        if snapshot.get("status") != "UPCOMING":
            continue
        event = events_by_id.get(match_id)
        if not event:
            continue
        status, home_score, away_score = _completed_score(event)
        if status == "UPCOMING" or status == "AWAITING_RESULT":
            continue
        snapshot.update({
            "status": status,
            "home_score": home_score,
            "away_score": away_score,
            "result_observed_at": now.isoformat(timespec="seconds"),
        })
        _write_json(SNAPSHOT_ROOT / f"{match_id}.json", snapshot)
        completed_updates += 1

    fixtures = []
    for league_id, events in scoreboards.items():
        for event in events:
            fixture = _event_fixture(event, league_id)
            if fixture is None:
                continue
            kickoff = _parse_datetime(fixture["kickoff_utc"])
            if kickoff is None or not now < kickoff <= end:
                continue
            if _completed_score(event)[0] != "UPCOMING":
                continue
            fixtures.append(fixture)
    fixtures.sort(key=lambda fixture: (fixture["kickoff_utc"], fixture["match_id"]))
    if max_matches is not None:
        fixtures = fixtures[:max_matches]

    teams = {}
    for fixture in fixtures:
        league_id = fixture["league_id"]
        for side in ("home", "away"):
            team_id = fixture[f"{side}_team_id"]
            teams[(league_id, team_id)] = fixture[f"{side}_team"]
    rosters, roster_errors = _retrieve_team_rosters(teams)
    team_times = _team_match_times(scoreboards)
    model = load_trained_model()
    snapshots_written = 0
    missing_rosters = 0

    for fixture in fixtures:
        match_id = fixture["match_id"]
        league_id = fixture["league_id"]
        kickoff = _parse_datetime(fixture["kickoff_utc"])
        if kickoff is None or kickoff <= now:
            continue
        team_data = {}
        features = {}
        for side in ("home", "away"):
            team_id = fixture[f"{side}_team_id"]
            roster = rosters.get((league_id, team_id))
            if roster is None:
                missing_rosters += 1
                break
            match_times = team_times.get(
                (league_id, fixture["season_year"], team_id),
                [],
            )
            matches_before_kickoff = bisect.bisect_left(match_times, kickoff.timestamp())
            team_data[f"{side}_team"] = roster
            features[f"{side}_team"] = _team_player_features(roster, matches_before_kickoff)
        if len(team_data) != 2:
            continue

        forecast = analyze_espn_fixture(fixture, model)
        previous = snapshots.get(match_id, {})
        snapshot = {
            "schema_version": 1,
            "match_id": match_id,
            "league_id": league_id,
            "season_year": fixture["season_year"],
            "kickoff_utc": fixture["kickoff_utc"],
            "home_team_id": fixture["home_team_id"],
            "away_team_id": fixture["away_team_id"],
            "home_team": fixture["home_team"],
            "away_team": fixture["away_team"],
            "status": "UPCOMING",
            "home_score": None,
            "away_score": None,
            "captured_at": now.isoformat(timespec="seconds"),
            "snapshot_revision_count": int(previous.get("snapshot_revision_count", 0)) + 1,
            "baseline_forecast": {
                "model_version": forecast["model_version"],
                "expected_home_goals": forecast["expected_home_goals"],
                "expected_away_goals": forecast["expected_away_goals"],
                "prob_home_win": forecast["prob_home_win"],
                "prob_draw": forecast["prob_draw"],
                "prob_away_win": forecast["prob_away_win"],
                "prob_over_2_5": forecast["prob_over_2_5"],
                "prob_btts": forecast["prob_btts"],
            },
            "home_team_snapshot": team_data["home_team"],
            "away_team_snapshot": team_data["away_team"],
            "home_player_features": features["home_team"],
            "away_player_features": features["away_team"],
        }
        _write_json(SNAPSHOT_ROOT / f"{match_id}.json", snapshot)
        snapshots[match_id] = snapshot
        snapshots_written += 1

    errors = scoreboard_errors + roster_errors
    if errors:
        logging.warning(
            "Player snapshot collection had %s scoreboard or roster failures.",
            len(errors),
        )
    return (
        len(fixtures),
        snapshots_written,
        completed_updates,
        missing_rosters,
        errors,
        snapshots,
    )


def _candidate_features(snapshot: dict[str, Any]) -> list[float]:
    forecast = snapshot["baseline_forecast"]
    values = [
        float(forecast["expected_home_goals"]),
        float(forecast["expected_away_goals"]),
    ]
    for side in ("home", "away"):
        player_features = snapshot[f"{side}_player_features"]
        values.extend(
            float(player_features[key])
            if player_features.get(key) is not None
            else float("nan")
            for key in PLAYER_FEATURE_KEYS
        )
    return values


PLAYER_FEATURE_KEYS = (
    "roster_players",
    "players_used",
    "team_matches",
    *(f"{metric}_per_team_match" for metric in PLAYER_METRICS),
    *(f"{metric}_coverage" for metric in PLAYER_METRICS),
)


def _valid_labeled_snapshot(snapshot: dict[str, Any]) -> bool:
    kickoff = _parse_datetime(snapshot.get("kickoff_utc"))
    captured = _parse_datetime(snapshot.get("captured_at"))
    if (
        snapshot.get("status") != "FINAL"
        or kickoff is None
        or captured is None
        or captured >= kickoff
        or not isinstance(snapshot.get("baseline_forecast"), dict)
    ):
        return False
    try:
        feature_values = _candidate_features(snapshot)
        home_score = int(snapshot["home_score"])
        away_score = int(snapshot["away_score"])
        probabilities = snapshot["baseline_forecast"]
        market_values = [
            float(probabilities[key])
            for key in (
                "prob_home_win",
                "prob_draw",
                "prob_away_win",
                "prob_over_2_5",
                "prob_btts",
            )
        ]
        expected_goals = [
            float(probabilities["expected_home_goals"]),
            float(probabilities["expected_away_goals"]),
        ]
    except (KeyError, TypeError, ValueError):
        return False
    return (
        0 <= min(home_score, away_score)
        and max(home_score, away_score) <= 20
        and all(math.isfinite(value) for value in expected_goals)
        and all(math.isfinite(value) and 0 <= value <= 1 for value in market_values)
        and not any(math.isinf(value) for value in feature_values)
    )


def _temporal_split(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ordered = sorted(rows, key=lambda row: (row["kickoff_utc"], row["match_id"]))
    kickoffs = sorted({row["kickoff_utc"] for row in ordered})
    if len(kickoffs) < 2:
        return [], []
    split_index = max(1, min(len(kickoffs) - 1, int(len(kickoffs) * 0.7)))
    cutoff = kickoffs[split_index]
    return (
        [row for row in ordered if row["kickoff_utc"] < cutoff],
        [row for row in ordered if row["kickoff_utc"] >= cutoff],
    )


def _poisson_probabilities(home_goals: float, away_goals: float) -> dict[str, float]:
    def distribution(expected: float) -> list[float]:
        probabilities = [math.exp(-expected)]
        for goals in range(1, 33):
            probabilities.append(probabilities[-1] * expected / goals)
        return probabilities

    home = distribution(home_goals)
    away = distribution(away_goals)
    home_win = draw = away_win = 0.0
    for home_score, home_probability in enumerate(home):
        for away_score, away_probability in enumerate(away):
            probability = home_probability * away_probability
            if home_score > away_score:
                home_win += probability
            elif home_score < away_score:
                away_win += probability
            else:
                draw += probability
    total = home_win + draw + away_win
    total_goals = home_goals + away_goals
    zero = math.exp(-total_goals)
    one = zero * total_goals
    two = one * total_goals / 2
    return {
        "prob_home_win": home_win / total,
        "prob_draw": draw / total,
        "prob_away_win": away_win / total,
        "prob_over_2_5": max(0.0, min(1.0, 1 - zero - one - two)),
        "prob_btts": (1 - math.exp(-home_goals)) * (1 - math.exp(-away_goals)),
    }


def _forecast_metrics(
    rows: list[dict[str, Any]],
    home_predictions: np.ndarray,
    away_predictions: np.ndarray,
    baseline: bool,
) -> dict[str, float | int]:
    goal_errors = []
    squared_errors = []
    brier_1x2 = []
    brier_over = []
    brier_btts = []
    for index, row in enumerate(rows):
        actual_home = int(row["home_score"])
        actual_away = int(row["away_score"])
        if baseline:
            probabilities = row["baseline_forecast"]
            predicted_home = float(probabilities["expected_home_goals"])
            predicted_away = float(probabilities["expected_away_goals"])
            market_probabilities = {
                key: float(probabilities[key])
                for key in (
                    "prob_home_win",
                    "prob_draw",
                    "prob_away_win",
                    "prob_over_2_5",
                    "prob_btts",
                )
            }
        else:
            predicted_home = float(np.clip(home_predictions[index], 0.2, 4.5))
            predicted_away = float(np.clip(away_predictions[index], 0.2, 4.5))
            market_probabilities = _poisson_probabilities(predicted_home, predicted_away)
        for predicted, actual in (
            (predicted_home, actual_home),
            (predicted_away, actual_away),
        ):
            error = predicted - actual
            goal_errors.append(abs(error))
            squared_errors.append(error**2)
        actual_outcome = (
            (1.0, 0.0, 0.0) if actual_home > actual_away
            else (0.0, 1.0, 0.0) if actual_home == actual_away
            else (0.0, 0.0, 1.0)
        )
        brier_1x2.append(sum(
            (market_probabilities[key] - target) ** 2
            for key, target in zip(
                ("prob_home_win", "prob_draw", "prob_away_win"),
                actual_outcome,
            )
        ))
        actual_over = float(actual_home + actual_away > 2.5)
        actual_btts = float(actual_home > 0 and actual_away > 0)
        brier_over.append((market_probabilities["prob_over_2_5"] - actual_over) ** 2)
        brier_btts.append((market_probabilities["prob_btts"] - actual_btts) ** 2)
    return {
        "matches": len(rows),
        "goal_mae": round(float(np.mean(goal_errors)), 4),
        "goal_rmse": round(float(math.sqrt(np.mean(squared_errors))), 4),
        "brier_1x2": round(float(np.mean(brier_1x2)), 4),
        "brier_over_2_5": round(float(np.mean(brier_over)), 4),
        "brier_btts": round(float(np.mean(brier_btts)), 4),
    }


def evaluate_player_model(snapshots: dict[str, dict[str, Any]]) -> dict[str, Any]:
    rows = [
        {
            **snapshot,
            "kickoff_utc": str(snapshot["kickoff_utc"]),
            "features": _candidate_features(snapshot),
        }
        for snapshot in snapshots.values()
        if _valid_labeled_snapshot(snapshot)
    ]
    training_rows, holdout_rows = _temporal_split(rows)
    report: dict[str, Any] = {
        "status": "collecting",
        "labeled_pre_match_snapshots": len(rows),
        "excluded_invalid_or_post_match_snapshots": len(snapshots) - len(rows),
        "training_matches": len(training_rows),
        "holdout_matches": len(holdout_rows),
        "minimum_training_matches": MIN_TRAINING_MATCHES,
        "minimum_holdout_matches": MIN_HOLDOUT_MATCHES,
        "baseline_model_versions": sorted({
            str(row["baseline_forecast"].get("model_version") or "unknown")
            for row in rows
        }),
        "feature_names": [
            "baseline_expected_home_goals",
            "baseline_expected_away_goals",
            *[f"home_{key}" for key in PLAYER_FEATURE_KEYS],
            *[f"away_{key}" for key in PLAYER_FEATURE_KEYS],
        ],
        "baseline": None,
        "player_candidate": None,
        "decision": "Insufficient de snapshots pré-match terminés pour un test temporel.",
    }
    if (
        len(training_rows) < MIN_TRAINING_MATCHES
        or len(holdout_rows) < MIN_HOLDOUT_MATCHES
    ):
        return report

    training_features = np.asarray([row["features"] for row in training_rows], dtype=float)
    holdout_features = np.asarray([row["features"] for row in holdout_rows], dtype=float)
    home_targets = np.asarray([row["home_score"] for row in training_rows], dtype=float)
    away_targets = np.asarray([row["away_score"] for row in training_rows], dtype=float)

    def make_model() -> Any:
        return make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            RandomForestRegressor(
                n_estimators=250,
                max_depth=8,
                min_samples_leaf=10,
                max_features=0.8,
                random_state=2026,
                n_jobs=-1,
            ),
        )

    home_model = make_model().fit(training_features, home_targets)
    away_model = make_model().fit(training_features, away_targets)
    home_predictions = home_model.predict(holdout_features)
    away_predictions = away_model.predict(holdout_features)
    baseline_home_predictions = np.asarray([
        row["baseline_forecast"]["expected_home_goals"]
        for row in holdout_rows
    ])
    baseline_away_predictions = np.asarray([
        row["baseline_forecast"]["expected_away_goals"]
        for row in holdout_rows
    ])
    baseline_metrics = _forecast_metrics(
        holdout_rows,
        baseline_home_predictions,
        baseline_away_predictions,
        baseline=True,
    )
    candidate_metrics = _forecast_metrics(
        holdout_rows,
        home_predictions,
        away_predictions,
        baseline=False,
    )
    improved_metrics = [
        metric for metric in ("goal_mae", "brier_1x2", "brier_over_2_5", "brier_btts")
        if candidate_metrics[metric] < baseline_metrics[metric]
    ]
    metric_deltas = {
        metric: round(candidate_metrics[metric] - baseline_metrics[metric], 4)
        for metric in ("goal_mae", "goal_rmse", "brier_1x2", "brier_over_2_5", "brier_btts")
    }
    report.update({
        "status": "evaluated",
        "holdout_from": min(row["kickoff_utc"] for row in holdout_rows),
        "holdout_through": max(row["kickoff_utc"] for row in holdout_rows),
        "baseline": baseline_metrics,
        "player_candidate": candidate_metrics,
        "improved_metrics": improved_metrics,
        "metric_deltas_candidate_minus_baseline": metric_deltas,
        "decision": (
            "Comparaison hors-échantillon disponible; le modèle actuel reste en production."
            if improved_metrics
            else "Le candidat joueurs ne surpasse aucune métrique de référence; conserver le modèle actuel."
        ),
    })
    return report


def collect_and_evaluate(
    now: datetime | None = None,
    max_matches: int | None = None,
) -> dict[str, Any]:
    started_at = now or datetime.now(timezone.utc)
    if started_at.tzinfo is None:
        raise ValueError("Collection time must be timezone-aware.")
    started_at = started_at.astimezone(timezone.utc)
    (
        fixture_count,
        snapshots_written,
        completed_updates,
        missing_rosters,
        errors,
        snapshots,
    ) = _collect_snapshots(started_at, SNAPSHOT_HORIZON, max_matches)
    evaluation = evaluate_player_model(snapshots)
    report = {
        "generated_at": started_at.isoformat(timespec="seconds"),
        "source": "ESPN",
        "collection_horizon_hours": SNAPSHOT_HORIZON.total_seconds() / 3600,
        "upcoming_fixtures_scanned": fixture_count,
        "pre_match_snapshots_written": snapshots_written,
        "completed_snapshots_updated": completed_updates,
        "fixtures_skipped_missing_roster": missing_rosters,
        "pending_snapshots": sum(
            snapshot.get("status") == "UPCOMING"
            for snapshot in snapshots.values()
        ),
        "collection_errors": len(errors),
        "sample_errors": errors[:20],
        "evaluation": evaluation,
    }
    _write_json(REPORT_PATH, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-matches", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.max_matches is not None and args.max_matches < 1:
        parser.error("--max-matches must be positive")

    if args.dry_run:
        now = datetime.now(timezone.utc)
        leagues = _read_catalog()
        calendar_years = list(range(now.year - 1, (now + SNAPSHOT_HORIZON).year + 1))
        scoreboards, errors = _collect_scoreboards(leagues, calendar_years)
        fixtures = []
        for league_id, events in scoreboards.items():
            for event in events:
                fixture = _event_fixture(event, league_id)
                kickoff = _parse_datetime(fixture["kickoff_utc"]) if fixture else None
                if (
                    fixture is not None
                    and kickoff is not None
                    and now < kickoff <= now + SNAPSHOT_HORIZON
                    and _completed_score(event)[0] == "UPCOMING"
                ):
                    fixtures.append(fixture)
        if args.max_matches is not None:
            fixtures = fixtures[:args.max_matches]
        print(json.dumps({
            "league_count": len(leagues),
            "upcoming_fixtures_in_window": len(fixtures),
            "distinct_team_rosters": len({
                (fixture["league_id"], fixture[f"{side}_team_id"])
                for fixture in fixtures
                for side in ("home", "away")
            }),
            "scoreboard_errors": len(errors),
        }, indent=2))
        return

    report = collect_and_evaluate(max_matches=args.max_matches)
    logging.info("Player snapshot report: %s", json.dumps(report["evaluation"]))
    if report["upcoming_fixtures_scanned"] and not report["pre_match_snapshots_written"]:
        raise RuntimeError("Upcoming fixtures were found, but no pre-match player snapshots were saved.")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    main()
