"""Collect ESPN match history and export a compact Worker prediction model."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import re
import statistics
import tempfile
import time
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import requests
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "worker" / "espn-league-ids.js"
CACHE_ROOT = ROOT / "data" / "espn_history" / "scoreboards"
REPORT_PATH = ROOT / "data" / "espn_history" / "collection-report.json"
TEAM_HISTORY_PATH = ROOT / "data" / "espn_history" / "team_recent_history.json"
MODEL_PATH = ROOT / "worker" / "trained-model.js"
TEAM_FEATURE_WINDOWS = (5, 10, 20)
TEAM_STATS_FIELDS = (
    "goals_for",
    "goals_against",
    "possession",
    "shots_on_target",
    "shots_on_target_against",
    "total_shots",
    "shot_assists",
    "fouls",
    "xg_for",
    "xg_against",
)
TEAM_SCHEDULE_FEATURE_NAMES = (
    "schedule_opponents_5",
    "schedule_opponent_elo_5",
    "schedule_opponent_goals_for_5",
    "schedule_opponent_goals_against_5",
    "schedule_opponent_shots_on_target_against_5",
    "schedule_opponent_xg_for_5",
    "schedule_opponent_xg_against_5",
    "schedule_opponent_xg_matches_5",
)
MATCH_CONTEXT_FEATURE_NAMES = (
    "home_attack_minus_away_defense_10",
    "away_attack_minus_home_defense_10",
    "home_minus_away_elo",
    "home_minus_away_schedule_elo_5",
)
DEFAULT_RECENT_FORM_DECAY = 0.55
TEAM_TREND_FEATURE_NAMES = (
    "ewma_goals_for_5",
    "trend_goals_for_5",
    "ewma_goals_against_5",
    "trend_goals_against_5",
    "ewma_shots_on_target_5",
    "trend_shots_on_target_5",
    "trend_goal_difference_10",
)
TEAM_FEATURE_NAMES = tuple(
    name
    for window in TEAM_FEATURE_WINDOWS
    for name in (
        f"matches_{window}",
        f"venue_matches_{window}",
        f"xg_matches_{window}",
        *(f"{field}_{window}" for field in TEAM_STATS_FIELDS),
        *(f"venue_{field}_{window}" for field in TEAM_STATS_FIELDS),
        f"opponent_elo_{window}",
    )
) + TEAM_SCHEDULE_FEATURE_NAMES + TEAM_TREND_FEATURE_NAMES + ("elo_rating",)
FEATURE_NAMES = (
    *(f"home_{name}" for name in TEAM_FEATURE_NAMES),
    *(f"away_{name}" for name in TEAM_FEATURE_NAMES),
    *MATCH_CONTEXT_FEATURE_NAMES,
    "league_home_goals",
    "league_away_goals",
)
TEAM_WINDOW = 10
TEAM_HISTORY_WINDOW = 20
OPPONENT_SCHEDULE_WINDOW = 5
LEAGUE_WINDOW = 2000
FALLBACK_HOME_GOALS = 1.45
FALLBACK_AWAY_GOALS = 1.15
INITIAL_ELO_RATING = 1500.0
ELO_K_FACTOR = 20.0
ELO_HOME_ADVANTAGE = 65.0
TRAINING_START_SEASON = 2023
TRAINING_SEASONS = tuple(
    range(TRAINING_START_SEASON, datetime.now(timezone.utc).year + 1)
)
STAT_FIELDS = {
    "possession": ("possessionPct", "possession"),
    "shots_on_target": ("shotsOnTarget",),
    "total_shots": ("totalShots",),
    "shot_assists": ("shotAssists",),
    "fouls": ("foulsCommitted", "fouls"),
    "xg": ("expectedGoals", "xG"),
}
DETAILED_STAT_FIELDS = (
    "possession",
    "shots_on_target",
    "total_shots",
    "shot_assists",
    "fouls",
)
FINAL_STATUSES = {"STATUS_FINAL", "STATUS_FULL_TIME", "STATUS_AFTER_EXTRA_TIME", "STATUS_AFTER_PENALTIES"}


def _read_catalog() -> list[str]:
    content = CATALOG_PATH.read_text(encoding="utf-8")
    return list(dict.fromkeys(re.findall(r'"([a-z0-9._]+)"', content)))


@lru_cache(maxsize=1)
def _colliding_cache_slugs() -> frozenset[str]:
    slugs = Counter(league_id.replace(".", "_") for league_id in _read_catalog())
    return frozenset(slug for slug, count in slugs.items() if count > 1)


def _parse_number(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        match = re.search(r"-?\d+(?:[.,]\d+)?", value.replace(",", "."))
        if not match:
            return None
        number = float(match.group())
    else:
        return None
    return number if math.isfinite(number) else None


def _statistics(competitor: dict[str, Any]) -> dict[str, float | None]:
    values = {
        str(item.get("name", "")).lower(): _parse_number(
            item.get("displayValue", item.get("value"))
        )
        for item in competitor.get("statistics", [])
        if isinstance(item, dict)
    }
    return {
        field: next(
            (values[key.lower()] for key in aliases if values.get(key.lower()) is not None),
            None,
        )
        for field, aliases in STAT_FIELDS.items()
    }


def _event_to_match(event: dict[str, Any], league_id: str) -> dict[str, Any] | None:
    status = event.get("status", {}).get("type", {})
    if not status.get("completed") and str(status.get("name", "")).upper() not in FINAL_STATUSES:
        return None

    try:
        season_year = int(event.get("season", {}).get("year"))
        kickoff = datetime.fromisoformat(
            str(event.get("date", "")).replace("Z", "+00:00")
        ).astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None

    competitors = (event.get("competitions") or [{}])[0].get("competitors", [])
    home = next((team for team in competitors if team.get("homeAway") == "home"), None)
    away = next((team for team in competitors if team.get("homeAway") == "away"), None)
    if home is None or away is None:
        return None

    home_goals = _parse_number(home.get("score"))
    away_goals = _parse_number(away.get("score"))
    if (
        home_goals is None
        or away_goals is None
        or not home_goals.is_integer()
        or not away_goals.is_integer()
        or min(home_goals, away_goals) < 0
        or max(home_goals, away_goals) > 20
    ):
        return None

    home_team = home.get("team") or {}
    away_team = away.get("team") or {}
    return {
        "event_id": str(event.get("id", "")),
        "league_id": league_id,
        "season_year": season_year,
        "kickoff": kickoff.isoformat(),
        "home_team_id": str(home_team.get("id", "")),
        "away_team_id": str(away_team.get("id", "")),
        "home_team": str(home_team.get("displayName", "")),
        "away_team": str(away_team.get("displayName", "")),
        "home_goals": int(home_goals),
        "away_goals": int(away_goals),
        "home_stats": _statistics(home),
        "away_stats": _statistics(away),
    }


def _scoreboard_path(league_id: str, calendar_year: int) -> Path:
    slug = league_id.replace(".", "_")
    if slug in _colliding_cache_slugs():
        digest = hashlib.sha256(league_id.encode("utf-8")).hexdigest()[:10]
        slug = f"{slug}-{digest}"
    return CACHE_ROOT / f"{slug}-{calendar_year}.json"


def _fetch_scoreboard(
    league_id: str,
    calendar_year: int,
    refresh_cache: bool,
) -> tuple[str, int, list[dict[str, Any]], str | None]:
    cache_path = _scoreboard_path(league_id, calendar_year)
    if cache_path.exists() and not refresh_cache:
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            return league_id, calendar_year, cached.get("events", []), None
        except (OSError, json.JSONDecodeError, AttributeError):
            logging.warning("Ignoring invalid ESPN cache file %s", cache_path)

    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league_id}/scoreboard"
    last_error = "Unknown ESPN request error"
    for attempt in range(4):
        try:
            response = requests.get(
                url,
                params={"dates": str(calendar_year), "limit": "1000"},
                headers={"User-Agent": "StrickAnalysis/1.0 (ESPN history training)"},
                timeout=(5, 25),
            )
            if response.status_code == 429 or response.status_code >= 500:
                retry_after = _parse_number(response.headers.get("Retry-After"))
                time.sleep(
                    min(retry_after or (2**attempt), 15)
                )
                response.raise_for_status()
            response.raise_for_status()
            data = response.json()
            events = data.get("events", [])
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                suffix=".tmp",
                prefix="scoreboard-",
                dir=cache_path.parent,
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(data, temporary_file, separators=(",", ":"))
            temporary_path.replace(cache_path)
            return league_id, calendar_year, events, None
        except (requests.RequestException, ValueError, OSError) as exc:
            last_error = str(exc)
            if attempt < 3:
                time.sleep(2**attempt)
    return league_id, calendar_year, [], last_error


def collect_matches(
    league_ids: list[str],
    calendar_years: range,
    max_workers: int,
    refresh_cache: bool,
    refresh_calendar_years: set[int] | frozenset[int] = frozenset(),
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    jobs = [
        (league_id, year)
        for league_id in league_ids
        for year in calendar_years
    ]
    unique_matches: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(
                _fetch_scoreboard,
                league_id,
                year,
                refresh_cache or year in refresh_calendar_years,
            ): (league_id, year)
            for league_id, year in jobs
        }
        for completed, future in enumerate(as_completed(futures), start=1):
            league_id, year = futures.pop(future)
            league_id, year, scoreboard_events, error = future.result()
            if error:
                errors.append({"league_id": league_id, "calendar_year": year, "error": error})
            else:
                for event in scoreboard_events:
                    match = _event_to_match(event, league_id)
                    if match is not None and match["event_id"]:
                        unique_matches[match["event_id"]] = match
            if completed % 50 == 0 or completed == len(jobs):
                logging.info("ESPN scoreboards: %s/%s completed", completed, len(jobs))

    return list(unique_matches.values()), errors


def _mean(values: list[float], fallback: float) -> float:
    return statistics.fmean(values) if values else fallback


def _exponentially_weighted_mean(
    history: list[dict[str, Any]],
    field: str,
    decay: float,
) -> float | None:
    weighted_values = [
        (float(match[field]), decay**age)
        for age, match in enumerate(reversed(history))
        if match.get(field) is not None
    ]
    total_weight = sum(weight for _, weight in weighted_values)
    if not total_weight:
        return None
    return sum(value * weight for value, weight in weighted_values) / total_weight


def _trend_features(
    history: list[dict[str, Any]],
    decay: float,
    fallback_goals_for: float,
    fallback_goals_against: float,
    fallback_shots_on_target: float,
) -> list[float]:
    weighted_goals_for = _exponentially_weighted_mean(history[-5:], "goals_for", decay)
    weighted_goals_against = _exponentially_weighted_mean(
        history[-5:],
        "goals_against",
        decay,
    )
    weighted_shots_on_target = _exponentially_weighted_mean(
        history[-5:],
        "shots_on_target",
        decay,
    )
    weighted_goal_difference = _exponentially_weighted_mean(
        [
            {**match, "goal_difference": match["goals_for"] - match["goals_against"]}
            for match in history[-10:]
        ],
        "goal_difference",
        decay,
    )

    def trend_delta(field: str, weighted: float | None, reverse: bool = False) -> float:
        values = [float(match[field]) for match in history[-5:] if match.get(field) is not None]
        if weighted is None or not values:
            return 0.0
        difference = weighted - statistics.fmean(values)
        return statistics.fmean(values) - weighted if reverse else difference

    return [
        weighted_goals_for if weighted_goals_for is not None else fallback_goals_for,
        trend_delta("goals_for", weighted_goals_for),
        weighted_goals_against if weighted_goals_against is not None else fallback_goals_against,
        trend_delta("goals_against", weighted_goals_against, reverse=True),
        weighted_shots_on_target if weighted_shots_on_target is not None else fallback_shots_on_target,
        trend_delta("shots_on_target", weighted_shots_on_target),
        weighted_goal_difference if weighted_goal_difference is not None else 0.0,
    ]


def _opponent_schedule_features(
    history: list[dict[str, Any]],
    home_goals: float,
    away_goals: float,
    side: str,
) -> list[float]:
    recent_opponents = history[-OPPONENT_SCHEDULE_WINDOW:]
    opponent_xg_matches = [
        match
        for match in recent_opponents
        if match.get("opponent_xg_for_10") is not None
        and match.get("opponent_xg_against_10") is not None
    ]
    return [
        float(len(recent_opponents)),
        _mean(
            [
                float(match["opponent_elo_rating"])
                for match in recent_opponents
                if match.get("opponent_elo_rating") is not None
            ],
            INITIAL_ELO_RATING,
        ),
        _mean(
            [
                float(match["opponent_goals_for_10"])
                for match in recent_opponents
                if match.get("opponent_goals_for_10") is not None
            ],
            home_goals if side == "home" else away_goals,
        ),
        _mean(
            [
                float(match["opponent_goals_against_10"])
                for match in recent_opponents
                if match.get("opponent_goals_against_10") is not None
            ],
            away_goals if side == "home" else home_goals,
        ),
        _mean(
            [
                float(match["opponent_shots_on_target_against_10"])
                for match in recent_opponents
                if match.get("opponent_shots_on_target_against_10") is not None
            ],
            4.0 if side == "home" else 3.8,
        ),
        _mean(
            [
                float(match["opponent_xg_for_10"])
                for match in recent_opponents
                if match.get("opponent_xg_for_10") is not None
            ],
            0.0,
        ),
        _mean(
            [
                float(match["opponent_xg_against_10"])
                for match in recent_opponents
                if match.get("opponent_xg_against_10") is not None
            ],
            0.0,
        ),
        float(len(opponent_xg_matches)),
    ]


def _recent_goal_stats(history: deque[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    result = {}
    recent = list(history)[-TEAM_WINDOW:]
    for venue in ("home", "away"):
        matches = [match for match in recent if match.get("venue") == venue]
        goals_for = sum(int(match["goals_for"]) for match in matches)
        goals_against = sum(int(match["goals_against"]) for match in matches)
        match_count = len(matches)
        result[venue] = {
            "matches": match_count,
            "goals_for": goals_for,
            "goals_against": goals_against,
            "goals_for_per_match": round(goals_for / match_count, 2) if match_count else None,
            "goals_against_per_match": (
                round(goals_against / match_count, 2) if match_count else None
            ),
        }
    return result


def _team_features(
    history: deque[dict[str, Any]],
    venue: str,
    league_home_goals: float,
    league_away_goals: float,
    elo_rating: float = INITIAL_ELO_RATING,
    recent_form_decay: float = DEFAULT_RECENT_FORM_DECAY,
) -> list[float]:
    fallback = {
        "goals_for": league_home_goals if venue == "home" else league_away_goals,
        "goals_against": league_away_goals if venue == "home" else league_home_goals,
        "possession": 50.0,
        "shots_on_target": 4.0 if venue == "home" else 3.8,
        "shots_on_target_against": 4.0 if venue == "away" else 3.8,
        "total_shots": 12.0 if venue == "home" else 11.0,
        "shot_assists": 3.0 if venue == "home" else 2.5,
        "fouls": 12.0 if venue == "home" else 13.0,
        "xg_for": 0.0,
        "xg_against": 0.0,
    }
    recent = list(history)
    features = []
    for window in TEAM_FEATURE_WINDOWS:
        window_history = recent[-window:]
        venue_history = [
            match for match in recent if match.get("venue") == venue
        ][-window:]
        feature_venue_history = venue_history or window_history
        features.extend((
            len(window_history),
            len(venue_history),
            sum(
                match.get("xg_for") is not None
                and match.get("xg_against") is not None
                for match in window_history
            ),
        ))
        features.extend(
            _mean(
                [
                    float(match[field])
                    for match in window_history
                    if match.get(field) is not None
                ],
                fallback[field],
            )
            for field in TEAM_STATS_FIELDS
        )
        features.extend(
            _mean(
                [
                    float(match[field])
                    for match in feature_venue_history
                    if match.get(field) is not None
                ],
                fallback[field],
            )
            for field in TEAM_STATS_FIELDS
        )
        features.append(_mean(
            [
                float(match["opponent_elo_rating"])
                for match in window_history
                if match.get("opponent_elo_rating") is not None
            ],
            INITIAL_ELO_RATING,
        ))
    return features + _opponent_schedule_features(
        recent,
        league_home_goals,
        league_away_goals,
        venue,
    ) + _trend_features(
        recent,
        recent_form_decay,
        fallback["goals_for"],
        fallback["goals_against"],
        fallback["shots_on_target"],
    ) + [elo_rating]


def _league_averages(
    history: deque[tuple[int, int]],
) -> tuple[float, float]:
    return (
        _mean([float(home) for home, _ in history], FALLBACK_HOME_GOALS),
        _mean([float(away) for _, away in history], FALLBACK_AWAY_GOALS),
    )


def _team_match_record(
    match: dict[str, Any],
    side: str,
    opponent_elo_rating: float,
    opponent_features: list[float],
) -> dict[str, Any]:
    opponent = "away" if side == "home" else "home"
    stats = match[f"{side}_stats"]
    opponent_stats = match[f"{opponent}_stats"]
    return {
        "event_id": match["event_id"],
        "league_id": match["league_id"],
        "opponent_id": match[f"{opponent}_team_id"],
        "opponent_name": match.get(f"{opponent}_team", ""),
        "opponent_elo_rating": round(opponent_elo_rating, 2),
        "opponent_goals_for_10": _team_feature_value(
            opponent_features,
            "goals_for_10",
        ),
        "opponent_goals_against_10": _team_feature_value(
            opponent_features,
            "goals_against_10",
        ),
        "opponent_shots_on_target_against_10": _team_feature_value(
            opponent_features,
            "shots_on_target_against_10",
        ),
        "opponent_xg_for_10": (
            _team_feature_value(opponent_features, "xg_for_10")
            if _team_feature_value(opponent_features, "xg_matches_10") > 0
            else None
        ),
        "opponent_xg_against_10": (
            _team_feature_value(opponent_features, "xg_against_10")
            if _team_feature_value(opponent_features, "xg_matches_10") > 0
            else None
        ),
        "goals_for": match[f"{side}_goals"],
        "goals_against": match[f"{opponent}_goals"],
        "venue": side,
        "kickoff": match["kickoff"],
        "possession": stats.get("possession"),
        "shots_on_target": stats.get("shots_on_target"),
        "shots_on_target_against": opponent_stats.get("shots_on_target"),
        "total_shots": stats.get("total_shots"),
        "shot_assists": stats.get("shot_assists"),
        "fouls": stats.get("fouls"),
        "xg_for": stats.get("xg"),
        "xg_against": opponent_stats.get("xg"),
    }


def _team_feature_value(features: list[float], name: str) -> float:
    return float(features[TEAM_FEATURE_NAMES.index(name)])


def _match_context_features(
    home_features: list[float],
    away_features: list[float],
) -> list[float]:
    return [
        _team_feature_value(home_features, "goals_for_10")
        - _team_feature_value(away_features, "goals_against_10"),
        _team_feature_value(away_features, "goals_for_10")
        - _team_feature_value(home_features, "goals_against_10"),
        _team_feature_value(home_features, "elo_rating")
        - _team_feature_value(away_features, "elo_rating"),
        _team_feature_value(home_features, "schedule_opponent_elo_5")
        - _team_feature_value(away_features, "schedule_opponent_elo_5"),
    ]


def build_training_data(
    matches: list[dict[str, Any]],
    training_seasons: tuple[int, ...] = TRAINING_SEASONS,
    recent_form_decay: float = DEFAULT_RECENT_FORM_DECAY,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not 0 < recent_form_decay <= 1:
        raise ValueError("recent_form_decay must be greater than 0 and at most 1.")
    ordered_matches = sorted(
        matches,
        key=lambda match: (match["kickoff"], match["event_id"]),
    )
    team_history: defaultdict[str, deque[dict[str, Any]]] = defaultdict(
        lambda: deque(maxlen=TEAM_HISTORY_WINDOW)
    )
    league_history: defaultdict[str, deque[tuple[int, int]]] = defaultdict(
        lambda: deque(maxlen=LEAGUE_WINDOW)
    )
    team_ratings: defaultdict[str, float] = defaultdict(lambda: INITIAL_ELO_RATING)
    training_rows: list[dict[str, Any]] = []

    offset = 0
    while offset < len(ordered_matches):
        kickoff = ordered_matches[offset]["kickoff"]
        group_end = offset + 1
        while group_end < len(ordered_matches) and ordered_matches[group_end]["kickoff"] == kickoff:
            group_end += 1
        same_kickoff = ordered_matches[offset:group_end]
        pregame_features_by_event: dict[str, tuple[list[float], list[float]]] = {}

        for match in same_kickoff:
            league_home, league_away = _league_averages(league_history[match["league_id"]])
            home_features = _team_features(
                team_history[match["home_team_id"]],
                "home",
                league_home,
                league_away,
                team_ratings[match["home_team_id"]],
                recent_form_decay,
            )
            away_features = _team_features(
                team_history[match["away_team_id"]],
                "away",
                league_home,
                league_away,
                team_ratings[match["away_team_id"]],
                recent_form_decay,
            )
            pregame_features_by_event[match["event_id"]] = (
                home_features,
                away_features,
            )
            if match["season_year"] in training_seasons:
                training_rows.append({
                    "event_id": match["event_id"],
                    "league_id": match["league_id"],
                    "kickoff": match["kickoff"],
                    "features": (
                        home_features
                        + away_features
                        + _match_context_features(home_features, away_features)
                        + [league_home, league_away]
                    ),
                    "targets": [match["home_goals"], match["away_goals"]],
                })

        rating_changes: defaultdict[str, float] = defaultdict(float)
        for match in same_kickoff:
            home_id = match["home_team_id"]
            away_id = match["away_team_id"]
            home_features, away_features = pregame_features_by_event[match["event_id"]]
            if home_id and away_id:
                home_rating = team_ratings[home_id]
                away_rating = team_ratings[away_id]
                expected_home = 1 / (
                    1 + 10 ** ((away_rating - home_rating - ELO_HOME_ADVANTAGE) / 400)
                )
                actual_home = (
                    1.0 if match["home_goals"] > match["away_goals"]
                    else 0.5 if match["home_goals"] == match["away_goals"]
                    else 0.0
                )
                change = ELO_K_FACTOR * (actual_home - expected_home)
                rating_changes[home_id] += change
                rating_changes[away_id] -= change
            if home_id:
                team_history[home_id].append(
                    _team_match_record(
                        match,
                        "home",
                        team_ratings[away_id],
                        away_features,
                    )
                )
            if away_id:
                team_history[away_id].append(
                    _team_match_record(
                        match,
                        "away",
                        team_ratings[home_id],
                        home_features,
                    )
                )
            league_history[match["league_id"]].append(
                (match["home_goals"], match["away_goals"])
            )
        for team_id, change in rating_changes.items():
            team_ratings[team_id] += change
        offset = group_end

    final_teams = {
        team_id: {
            "stats": [
                round(value, 4)
                for value in _team_features(
                    history,
                    "home",
                    FALLBACK_HOME_GOALS,
                    FALLBACK_AWAY_GOALS,
                    team_ratings[team_id],
                    recent_form_decay,
                )
            ],
            "home_stats": [
                round(value, 4)
                for value in _team_features(
                    history,
                    "home",
                    FALLBACK_HOME_GOALS,
                    FALLBACK_AWAY_GOALS,
                    team_ratings[team_id],
                    recent_form_decay,
                )
            ],
            "away_stats": [
                round(value, 4)
                for value in _team_features(
                    history,
                    "away",
                    FALLBACK_HOME_GOALS,
                    FALLBACK_AWAY_GOALS,
                    team_ratings[team_id],
                    recent_form_decay,
                )
            ],
            "matches": len(history),
            "home_matches": sum(match["venue"] == "home" for match in history),
            "away_matches": sum(match["venue"] == "away" for match in history),
            "recent_goal_stats": _recent_goal_stats(history),
            "recent_matches": list(history),
            "stats_matches": sum(
                any(
                    match.get(field) is not None
                    for field in DETAILED_STAT_FIELDS
                )
                for match in history
            ),
            "complete_stats_matches": sum(
                all(match.get(field) is not None for field in DETAILED_STAT_FIELDS)
                for match in history
            ),
            "home_stats_matches": sum(
                match["venue"] == "home"
                and any(
                    match.get(field) is not None
                    for field in DETAILED_STAT_FIELDS
                )
                for match in history
            ),
            "away_stats_matches": sum(
                match["venue"] == "away"
                and any(
                    match.get(field) is not None
                    for field in DETAILED_STAT_FIELDS
                )
                for match in history
            ),
            "data_through": max(match["kickoff"] for match in history)[:10],
            "elo_rating": round(team_ratings[team_id], 2),
        }
        for team_id, history in team_history.items()
        if team_id
    }
    final_leagues = {}
    for league_id, history in league_history.items():
        home_goals, away_goals = _league_averages(history)
        final_leagues[league_id] = {
            "home": round(home_goals, 4),
            "away": round(away_goals, 4),
            "matches": len(history),
        }
    return training_rows, {"teams": final_teams, "leagues": final_leagues}


def _poisson_baseline(features: list[float]) -> tuple[float, float]:
    away_offset = (
        len(TEAM_FEATURE_NAMES)
        if len(features) == len(FEATURE_NAMES)
        else (len(features) - 2) // 2
    )
    league_home = max(features[-2], 0.2)
    league_away = max(features[-1], 0.2)
    if len(features) == len(FEATURE_NAMES):
        home_goals_for = TEAM_FEATURE_NAMES.index("goals_for_10")
        home_goals_against = TEAM_FEATURE_NAMES.index("goals_against_10")
        away_goals_for = away_offset + home_goals_for
        away_goals_against = away_offset + home_goals_against
    else:
        home_goals_for, home_goals_against = 0, 1
        away_goals_for, away_goals_against = away_offset, away_offset + 1
    home_goals = features[home_goals_for] * features[away_goals_against] / league_home
    away_goals = features[away_goals_for] * features[home_goals_against] / league_away
    return max(0.2, min(home_goals, 4.5)), max(0.2, min(away_goals, 4.5))


def _model_metrics(
    targets: np.ndarray,
    predictions: np.ndarray,
    baseline_predictions: np.ndarray,
) -> dict[str, dict[str, float]]:
    metrics: dict[str, dict[str, float]] = {}
    for index, side in enumerate(("home", "away")):
        metrics[side] = {
            "mae": round(float(mean_absolute_error(targets[:, index], predictions[:, index])), 4),
            "rmse": round(float(math.sqrt(mean_squared_error(targets[:, index], predictions[:, index]))), 4),
            "poisson_baseline_mae": round(
                float(mean_absolute_error(targets[:, index], baseline_predictions[:, index])),
                4,
            ),
        }
    return metrics


def _poisson_probabilities(home_goals: float, away_goals: float) -> tuple[float, float, float, float, float]:
    total_goals = home_goals + away_goals
    probability_zero = math.exp(-total_goals)
    probability_one = probability_zero * total_goals
    probability_two = probability_one * total_goals / 2
    over = max(0.0, min(1.0, 1 - probability_zero - probability_one - probability_two))
    both_score = (1 - math.exp(-home_goals)) * (1 - math.exp(-away_goals))

    def distribution(expected: float) -> list[float]:
        values = [math.exp(-expected)]
        cumulative = values[0]
        for goals in range(1, 33):
            if cumulative >= 1 - 1e-12:
                break
            probability = values[-1] * expected / goals
            values.append(probability)
            cumulative += probability
        return values

    home = distribution(home_goals)
    away = distribution(away_goals)
    outcomes = [0.0, 0.0, 0.0]
    for home_score, home_probability in enumerate(home):
        for away_score, away_probability in enumerate(away):
            result_index = 0 if home_score > away_score else 1 if home_score == away_score else 2
            outcomes[result_index] += home_probability * away_probability
    outcome_total = sum(outcomes)
    return (
        over,
        both_score,
        outcomes[0] / outcome_total,
        outcomes[1] / outcome_total,
        outcomes[2] / outcome_total,
    )


def _market_metrics(targets: np.ndarray, expected_goals: np.ndarray) -> dict[str, float]:
    over_brier = 0.0
    btts_brier = 0.0
    outcome_brier = 0.0
    for target, expected in zip(targets, expected_goals):
        over, btts, home_win, draw, away_win = _poisson_probabilities(
            float(expected[0]),
            float(expected[1]),
        )
        over_brier += (over - float(sum(target) > 2.5)) ** 2
        btts_brier += (btts - float(target[0] > 0 and target[1] > 0)) ** 2
        result = 0 if target[0] > target[1] else 1 if target[0] == target[1] else 2
        outcome_probabilities = (home_win, draw, away_win)
        outcome_brier += sum(
            (probability - float(index == result)) ** 2
            for index, probability in enumerate(outcome_probabilities)
        ) / 3
    count = len(targets)
    return {
        "brier_over_2_5": round(over_brier / count, 4),
        "brier_btts": round(btts_brier / count, 4),
        "brier_1x2": round(outcome_brier / count, 4),
    }


def _chronological_cut(rows: list[dict[str, Any]], fraction: float) -> int:
    cutoff = min(len(rows) - 1, max(1, int(len(rows) * fraction)))
    while (
        cutoff > 0
        and cutoff < len(rows)
        and rows[cutoff - 1]["kickoff"] == rows[cutoff]["kickoff"]
    ):
        cutoff -= 1
    if cutoff == 0:
        first_kickoff = rows[0]["kickoff"]
        while cutoff < len(rows) and rows[cutoff]["kickoff"] == first_kickoff:
            cutoff += 1
    return cutoff


def _competition_weights(
    rows: list[dict[str, Any]],
    indices: np.ndarray,
) -> np.ndarray:
    league_counts = Counter(rows[int(index)]["league_id"] for index in indices)
    weights = np.asarray(
        [
            1 / math.sqrt(max(100, league_counts[rows[int(index)]["league_id"]]))
            for index in indices
        ],
        dtype=np.float64,
    )
    return weights / weights.mean()


def _market_brier_score(
    targets: np.ndarray,
    expected_goals: np.ndarray,
    sample_weights: np.ndarray,
) -> float:
    home_goals = np.clip(expected_goals[:, 0], 0.2, 4.5)
    away_goals = np.clip(expected_goals[:, 1], 0.2, 4.5)
    total_goals = home_goals + away_goals
    probability_zero = np.exp(-total_goals)
    probability_one = probability_zero * total_goals
    probability_two = probability_one * total_goals / 2
    over = np.clip(1 - probability_zero - probability_one - probability_two, 0, 1)
    btts = (1 - np.exp(-home_goals)) * (1 - np.exp(-away_goals))

    max_goals = 24
    home_distribution = np.empty((len(targets), max_goals + 1), dtype=np.float64)
    away_distribution = np.empty_like(home_distribution)
    home_distribution[:, 0] = np.exp(-home_goals)
    away_distribution[:, 0] = np.exp(-away_goals)
    for goals in range(1, max_goals + 1):
        home_distribution[:, goals] = (
            home_distribution[:, goals - 1] * home_goals / goals
        )
        away_distribution[:, goals] = (
            away_distribution[:, goals - 1] * away_goals / goals
        )
    home_cdf = np.cumsum(home_distribution, axis=1)
    away_cdf = np.cumsum(away_distribution, axis=1)
    outcomes = np.column_stack((
        np.sum(home_distribution[:, 1:] * away_cdf[:, :-1], axis=1),
        np.sum(home_distribution * away_distribution, axis=1),
        np.sum(away_distribution[:, 1:] * home_cdf[:, :-1], axis=1),
    ))
    outcomes /= outcomes.sum(axis=1, keepdims=True)

    actual_results = np.where(
        targets[:, 0] > targets[:, 1],
        0,
        np.where(targets[:, 0] == targets[:, 1], 1, 2),
    )
    actual_outcomes = np.eye(3, dtype=np.float64)[actual_results]
    over_brier = (over - (targets.sum(axis=1) > 2.5)) ** 2
    btts_brier = (btts - ((targets[:, 0] > 0) & (targets[:, 1] > 0))) ** 2
    outcomes_brier = np.mean((outcomes - actual_outcomes) ** 2, axis=1)
    return float(np.average(
        (over_brier + btts_brier + outcomes_brier) / 3,
        weights=sample_weights,
    ))


def _select_blend_weights(
    targets: np.ndarray,
    ml_predictions: np.ndarray,
    poisson_predictions: np.ndarray,
    sample_weights: np.ndarray,
) -> dict[str, float]:
    candidates = [index / 10 for index in range(1, 10)]
    best: tuple[float, float, float, float] | None = None
    for home_weight in candidates:
        for away_weight in candidates:
            blend = np.column_stack((
                home_weight * ml_predictions[:, 0]
                + (1 - home_weight) * poisson_predictions[:, 0],
                away_weight * ml_predictions[:, 1]
                + (1 - away_weight) * poisson_predictions[:, 1],
            ))
            score = _market_brier_score(targets, blend, sample_weights)
            candidate = (score, -home_weight - away_weight, home_weight, away_weight)
            if best is None or candidate < best:
                best = candidate
    if best is None:
        raise ValueError("Could not calibrate the Poisson/ML blend weights.")
    return {"home": best[2], "away": best[3]}


def _fit_forests(
    rows: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, float]]:
    if len(rows) < 100:
        raise ValueError(f"Only {len(rows)} usable ESPN training matches; at least 100 are required.")

    features = np.asarray([row["features"] for row in rows], dtype=np.float64)
    targets = np.asarray([row["targets"] for row in rows], dtype=np.float64)
    train_end = _chronological_cut(rows, 0.7)
    calibration_end = _chronological_cut(rows, 0.85)
    if train_end < 1 or calibration_end <= train_end or calibration_end >= len(rows):
        raise ValueError("ESPN history does not contain enough chronological groups for validation.")
    leaf_size = max(5, min(40, int(train_end * 0.002)))

    def fit(indices: np.ndarray) -> list[RandomForestRegressor]:
        sample_weights = _competition_weights(rows, indices)
        forests = []
        for target_index in range(2):
            forest = RandomForestRegressor(
                n_estimators=24,
                max_depth=6,
                min_samples_leaf=leaf_size,
                max_features=0.9,
                random_state=2026 + target_index,
                n_jobs=-1,
            )
            forest.fit(
                features[indices],
                targets[indices, target_index],
                sample_weight=sample_weights,
            )
            forests.append(forest)
        return forests

    train_indices = np.arange(train_end)
    calibration_indices = np.arange(train_end, calibration_end)
    validation_indices = np.arange(calibration_end, len(rows))
    calibration_forests = fit(train_indices)
    calibration_features = features[calibration_indices]
    calibration_targets = targets[calibration_indices]
    calibration_baseline = np.asarray(
        [_poisson_baseline(row) for row in calibration_features],
        dtype=np.float64,
    )
    calibration_ml = np.column_stack(
        [forest.predict(calibration_features) for forest in calibration_forests]
    )
    calibration_weights = _competition_weights(rows, calibration_indices)
    blend_weights = _select_blend_weights(
        calibration_targets,
        calibration_ml,
        calibration_baseline,
        calibration_weights,
    )

    validation_forests = fit(np.arange(calibration_end))
    validation_features = features[validation_indices]
    validation_targets = targets[validation_indices]
    validation_baseline = np.asarray(
        [_poisson_baseline(row) for row in validation_features],
        dtype=np.float64,
    )
    validation_ml = np.column_stack(
        [forest.predict(validation_features) for forest in validation_forests]
    )
    validation_ensemble = np.column_stack([
        blend_weights[side] * validation_ml[:, index]
        + (1 - blend_weights[side]) * validation_baseline[:, index]
        for index, side in enumerate(("home", "away"))
    ])
    forest_metrics = _model_metrics(
        validation_targets,
        validation_ml,
        validation_baseline,
    )
    forest_metrics["markets"] = _market_metrics(validation_targets, validation_ml)
    hybrid_metrics = _model_metrics(
        validation_targets,
        validation_ensemble,
        validation_baseline,
    )
    hybrid_metrics["markets"] = _market_metrics(validation_targets, validation_ensemble)
    poisson_metrics = _model_metrics(
        validation_targets,
        validation_baseline,
        validation_baseline,
    )
    poisson_metrics["markets"] = _market_metrics(validation_targets, validation_baseline)
    metrics = {
        "train_matches": train_end,
        "calibration_matches": calibration_end - train_end,
        "validation_matches": len(rows) - calibration_end,
        "validation_competitions": len({
            row["league_id"] for row in rows[calibration_end:]
        }),
        "calibration_from": rows[train_end]["kickoff"][:10],
        "validation_from": rows[calibration_end]["kickoff"][:10],
        "calibrated_ml_weights": blend_weights,
        "random_forest": forest_metrics,
        "hybrid": hybrid_metrics,
        "poisson_baseline": poisson_metrics,
    }

    final_forests = fit(np.arange(len(rows)))
    return {
        "home": [_export_tree(estimator) for estimator in final_forests[0].estimators_],
        "away": [_export_tree(estimator) for estimator in final_forests[1].estimators_],
    }, metrics, blend_weights


def _export_tree(estimator: Any) -> dict[str, list[Any]]:
    tree = estimator.tree_
    return {
        "left": tree.children_left.astype(int).tolist(),
        "right": tree.children_right.astype(int).tolist(),
        "feature": tree.feature.astype(int).tolist(),
        "threshold": [round(float(value), 6) for value in tree.threshold],
        "value": [round(float(value[0][0]), 6) for value in tree.value],
    }


def train_and_export(
    matches: list[dict[str, Any]],
    training_seasons: tuple[int, ...] = TRAINING_SEASONS,
    recent_form_decay: float = DEFAULT_RECENT_FORM_DECAY,
) -> dict[str, Any]:
    rows, current_state = build_training_data(
        matches,
        training_seasons,
        recent_form_decay,
    )
    models, validation, blend_weights = _fit_forests(rows)
    training_dates = [row["kickoff"] for row in rows]
    export_teams = {
        team_id: {
            name: value
            for name, value in team.items()
            if name != "recent_matches"
        }
        for team_id, team in current_state["teams"].items()
    }
    serialized_history = json.dumps(
        {
            team_id: team["recent_matches"]
            for team_id, team in current_state["teams"].items()
        },
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    TEAM_HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_history_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".tmp",
            prefix="team-history-",
            dir=TEAM_HISTORY_PATH.parent,
            delete=False,
        ) as temporary_file:
            temporary_history_path = Path(temporary_file.name)
            temporary_file.write(serialized_history)
        temporary_history_path.replace(TEAM_HISTORY_PATH)
        temporary_history_path = None
    finally:
        if temporary_history_path is not None:
            temporary_history_path.unlink(missing_ok=True)
    payload = {
        "version": "espn-hybrid-" + "-".join(map(str, training_seasons)) + "-v5",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "training_seasons": list(training_seasons),
        "training_matches": len(rows),
        "data_through": max(match["kickoff"] for match in matches)[:10],
        "team_window": TEAM_WINDOW,
        "team_history_window": TEAM_HISTORY_WINDOW,
        "team_feature_windows": list(TEAM_FEATURE_WINDOWS),
        "team_feature_count": len(TEAM_FEATURE_NAMES),
        "team_feature_names": list(TEAM_FEATURE_NAMES),
        "match_context_feature_names": list(MATCH_CONTEXT_FEATURE_NAMES),
        "recent_form_decay": recent_form_decay,
        "xg_training_matches": sum(
            match["season_year"] in training_seasons
            and match["home_stats"].get("xg") is not None
            and match["away_stats"].get("xg") is not None
            for match in matches
        ),
        "features": list(FEATURE_NAMES),
        "validation": validation,
        "blend_weights": blend_weights,
        "global_baseline": {
            "home": round(
                _mean([float(match["home_goals"]) for match in matches], FALLBACK_HOME_GOALS),
                4,
            ),
            "away": round(
                _mean([float(match["away_goals"]) for match in matches], FALLBACK_AWAY_GOALS),
                4,
            ),
        },
        "teams": export_teams,
        "leagues": current_state["leagues"],
        "forests": models,
    }
    serialized_model = (
        "export const TRAINED_MODEL = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        + ";\n"
    )
    temporary_model_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".tmp",
            prefix="trained-model-",
            dir=MODEL_PATH.parent,
            delete=False,
        ) as temporary_file:
            temporary_model_path = Path(temporary_file.name)
            temporary_file.write(serialized_model)
        temporary_model_path.replace(MODEL_PATH)
        temporary_model_path = None
    finally:
        if temporary_model_path is not None:
            temporary_model_path.unlink(missing_ok=True)
    payload["training_date_range"] = [
        min(training_dates)[:10],
        max(training_dates)[:10],
    ]
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-workers", type=int, default=6)
    parser.add_argument("--refresh-cache", action="store_true")
    parser.add_argument(
        "--no-refresh-recent-years",
        action="store_true",
        help="Reuse cached scoreboards for the current and previous calendar year.",
    )
    parser.add_argument(
        "--seasons",
        default=",".join(map(str, TRAINING_SEASONS)),
        help="Comma-separated ESPN season years used for training.",
    )
    parser.add_argument(
        "--recent-form-decay",
        type=float,
        default=DEFAULT_RECENT_FORM_DECAY,
        help="Per-match decay factor for exponentially weighted recent form (0, 1].",
    )
    args = parser.parse_args()
    if args.max_workers < 1 or args.max_workers > 12:
        parser.error("--max-workers must be between 1 and 12")
    if not 0 < args.recent_form_decay <= 1:
        parser.error("--recent-form-decay must be greater than 0 and at most 1")

    training_seasons = tuple(sorted({int(year) for year in args.seasons.split(",")}))
    if len(training_seasons) < 3:
        parser.error("Provide at least three season years.")

    current_year = datetime.now(timezone.utc).year
    calendar_years = range(min(training_seasons) - 1, current_year + 1)
    refresh_calendar_years = (
        frozenset()
        if args.no_refresh_recent_years
        else frozenset((current_year - 1, current_year))
    )
    league_ids = _read_catalog()
    logging.info(
        "Collecting %s ESPN competitions for calendar years %s-%s; training seasons: %s",
        len(league_ids),
        calendar_years.start,
        calendar_years.stop - 1,
        training_seasons,
    )
    logging.info(
        "Refreshing ESPN scoreboards for calendar years: %s",
        sorted(calendar_years) if args.refresh_cache else sorted(refresh_calendar_years),
    )
    matches, errors = collect_matches(
        league_ids,
        calendar_years,
        args.max_workers,
        args.refresh_cache,
        refresh_calendar_years,
    )
    match_counts_by_season: defaultdict[str, int] = defaultdict(int)
    match_counts_by_league: defaultdict[str, int] = defaultdict(int)
    for match in matches:
        match_counts_by_season[str(match["season_year"])] += 1
        if match["season_year"] in training_seasons:
            match_counts_by_league[match["league_id"]] += 1
    missing_training_competitions = [
        league_id
        for league_id in league_ids
        if match_counts_by_league[league_id] == 0
    ]
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        json.dumps(
            {
                "completed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "catalog_competitions": len(league_ids),
                "calendar_years": list(calendar_years),
                "refreshed_calendar_years": (
                    list(calendar_years)
                    if args.refresh_cache
                    else sorted(refresh_calendar_years.intersection(calendar_years))
                ),
                "training_seasons": list(training_seasons),
                "completed_matches": len(matches),
                "completed_matches_by_season": dict(sorted(match_counts_by_season.items())),
                "training_matches_by_competition": dict(sorted(match_counts_by_league.items())),
                "competitions_without_training_matches": missing_training_competitions,
                "matches_missing_team_ids": sum(
                    not match["home_team_id"] or not match["away_team_id"]
                    for match in matches
                ),
                "matches_without_any_team_statistics": sum(
                    not any(
                        value is not None
                        for side in ("home", "away")
                        for value in match[f"{side}_stats"].values()
                    )
                    for match in matches
                ),
                "failed_scoreboards": errors,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    logging.info(
        "Collected %s completed ESPN matches; %s scoreboard requests failed.",
        len(matches),
        len(errors),
    )
    if not matches:
        raise RuntimeError("ESPN history collection returned no completed matches.")

    payload = train_and_export(matches, training_seasons, args.recent_form_decay)
    logging.info(
        "Exported %s from %s matches to %s",
        payload["version"],
        payload["training_matches"],
        MODEL_PATH,
    )
    logging.info("Chronological holdout metrics: %s", json.dumps(payload["validation"]))
    logging.info("Model data covers matches through %s", payload["data_through"])


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    main()
