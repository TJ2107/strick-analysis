"""Inference helpers for the compact ESPN model shared with the Cloudflare Worker."""

from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path
from typing import Any


MODEL_PATH = Path(__file__).resolve().parents[1] / "worker" / "trained-model.js"
MODEL_PREFIX = "export const TRAINED_MODEL = "
MARKETS = (
    ("+ DE 2,5 BUTS", "prob_over_2_5"),
    ("- DE 3 BUTS", "prob_under_2_5"),
    ("BTTS", "prob_btts"),
)


def load_trained_model(path: Path = MODEL_PATH) -> dict[str, Any]:
    source = path.read_text(encoding="utf-8")
    if not source.startswith(MODEL_PREFIX):
        raise ValueError(f"{path} does not contain an exported ESPN model.")
    payload = source[len(MODEL_PREFIX):].strip()
    if not payload.endswith(";"):
        raise ValueError(f"{path} has an incomplete ESPN model export.")
    model = json.loads(payload[:-1])
    if not model.get("forests", {}).get("home") or not model.get("forests", {}).get("away"):
        raise ValueError(f"{path} does not contain both trained goal models.")
    blend_weights = model.get("blend_weights", {})
    if any(
        not isinstance(blend_weights.get(side), (int, float))
        or not 0 <= blend_weights[side] <= 1
        for side in ("home", "away")
    ):
        raise ValueError(f"{path} does not contain valid Poisson/ML blend weights.")
    return model


def _team_features(
    team_id: Any,
    side: str,
    league: dict[str, Any],
    model: dict[str, Any],
) -> tuple[list[float], int]:
    team = model["teams"].get(str(team_id or ""))
    model_features = model.get("features", [])
    expected_stats = int(model.get(
        "team_feature_count",
        (len(model_features) - 2) // 2 if len(model_features) >= 8 else 6,
    ))
    team_stats = (
        team.get(f"{side}_stats", team.get("stats", []))
        if team
        else []
    )
    if len(team_stats) == expected_stats:
        return team_stats, int(team.get("matches", 0))

    home_goals = league.get("home", model["global_baseline"]["home"])
    away_goals = league.get("away", model["global_baseline"]["away"])
    feature_names = model.get("team_feature_names")
    if isinstance(feature_names, list) and len(feature_names) == expected_stats:
        fallback_stats = []
        for name in feature_names:
            field = name.removeprefix("venue_")
            if field.startswith(("matches_", "venue_matches_", "xg_matches_")):
                value = 0.0
            elif field.startswith("goals_for_"):
                value = home_goals if side == "home" else away_goals
            elif field.startswith("goals_against_"):
                value = away_goals if side == "home" else home_goals
            elif field.startswith("ewma_goals_for_"):
                value = home_goals if side == "home" else away_goals
            elif field.startswith("ewma_goals_against_"):
                value = away_goals if side == "home" else home_goals
            elif field.startswith("ewma_shots_on_target_"):
                value = 4.0 if side == "home" else 3.8
            elif field.startswith("xg_for_"):
                value = 0.0
            elif field.startswith("xg_against_"):
                value = 0.0
            elif field.startswith("shots_on_target_against_"):
                value = 4.0 if side == "away" else 3.8
            elif field == "schedule_opponents_5" or field == "schedule_opponent_xg_matches_5":
                value = 0.0
            elif field == "schedule_opponent_elo_5":
                value = 1500.0
            elif field == "schedule_opponent_goals_for_5":
                value = home_goals if side == "home" else away_goals
            elif field == "schedule_opponent_goals_against_5":
                value = away_goals if side == "home" else home_goals
            elif field == "schedule_opponent_shots_on_target_against_5":
                value = 4.0 if side == "away" else 3.8
            elif field == "schedule_opponent_xg_for_5":
                value = 0.0
            elif field == "schedule_opponent_xg_against_5":
                value = 0.0
            elif field.startswith("opponent_elo_") or field == "elo_rating":
                value = 1500.0
            elif field.startswith("possession_"):
                value = 50.0
            elif field.startswith("shots_on_target_"):
                value = 4.0 if side == "home" else 3.8
            elif field.startswith("total_shots_"):
                value = 12.0 if side == "home" else 11.0
            elif field.startswith("shot_assists_"):
                value = 3.0 if side == "home" else 2.5
            elif field.startswith("fouls_"):
                value = 12.0 if side == "home" else 13.0
            else:
                value = 0.0
            fallback_stats.append(value)
        return fallback_stats, 0

    has_venue_features = expected_stats == 10
    if side == "home":
        fallback = [home_goals, away_goals, 50.0, 4.0, 12.0, 3.0, 12.0]
    else:
        fallback = [away_goals, home_goals, 50.0, 3.8, 11.0, 2.5, 13.0]
    if has_venue_features:
        fallback.extend((fallback[0], fallback[1], 1500.0))
    else:
        fallback.pop(5)
    return fallback, 0


def _team_data_coverage(
    team_id: Any,
    venue: str,
    model: dict[str, Any],
) -> dict[str, Any]:
    team = model["teams"].get(str(team_id or "")) or {}
    model_features = model.get("features", [])
    expected_stats = int(model.get(
        "team_feature_count",
        (len(model_features) - 2) // 2 if len(model_features) >= 8 else 6,
    ))
    is_current_model = expected_stats > 6
    window = int(
        model.get(
            "team_history_window",
            10 if is_current_model else 5,
        )
    )
    venue_window = window if model.get("team_history_window") else (
        5 if is_current_model else window
    )
    team_stats = team.get(f"{venue}_stats", team.get("stats", []))
    recent_matches = min(max(int(team.get("matches", 0)), 0), window)
    return {
        "recent_matches": recent_matches,
        "window": window,
        "venue_matches": min(
            max(int(team.get(f"{venue}_matches", 0)), 0),
            venue_window,
        ),
        "venue_window": venue_window,
        "detailed_stats_matches": min(
            max(int(team.get("complete_stats_matches", team.get("stats_matches", 0))), 0),
            window,
        ),
        "available_stats_matches": min(
            max(int(team.get("stats_matches", 0)), 0),
            window,
        ),
        "used_fallback": (
            recent_matches == 0
            or not isinstance(team_stats, list)
            or len(team_stats) != expected_stats
        ),
        "data_through": team.get("data_through") or model.get("data_through"),
    }


def _team_recent_goal_stats(team_id: Any, model: dict[str, Any]) -> dict[str, Any] | None:
    team = model.get("teams", {}).get(str(team_id or ""))
    if not team:
        return None
    stats = team.get("recent_goal_stats")
    return stats if isinstance(stats, dict) else None


def _match_context_features(
    home_features: list[float],
    away_features: list[float],
    team_feature_names: list[str],
) -> list[float]:
    def value(features: list[float], name: str) -> float:
        return float(features[team_feature_names.index(name)])

    return [
        value(home_features, "goals_for_10") - value(away_features, "goals_against_10"),
        value(away_features, "goals_for_10") - value(home_features, "goals_against_10"),
        value(home_features, "elo_rating") - value(away_features, "elo_rating"),
        value(home_features, "schedule_opponent_elo_5")
        - value(away_features, "schedule_opponent_elo_5"),
    ]


def _predict_forest(forest: list[dict[str, Any]], features: list[float]) -> float:
    predictions = []
    for tree in forest:
        node = 0
        while tree["left"][node] != -1:
            feature_index = tree["feature"][node]
            node = (
                tree["left"][node]
                if features[feature_index] <= tree["threshold"][node]
                else tree["right"][node]
            )
        predictions.append(tree["value"][node])
    return sum(predictions) / len(predictions)


def _poisson_distribution(expected_goals: float) -> list[float]:
    probabilities = [math.exp(-expected_goals)]
    cumulative = probabilities[0]
    for goals in range(1, 33):
        if cumulative >= 1 - 1e-12:
            break
        probability = probabilities[-1] * expected_goals / goals
        probabilities.append(probability)
        cumulative += probability
    return probabilities


def _one_x_two(home_expected: float, away_expected: float) -> tuple[float, float, float]:
    home = _poisson_distribution(home_expected)
    away = _poisson_distribution(away_expected)
    home_win = 0.0
    draw = 0.0
    away_win = 0.0
    for home_goals, home_probability in enumerate(home):
        for away_goals, away_probability in enumerate(away):
            probability = home_probability * away_probability
            if home_goals > away_goals:
                home_win += probability
            elif home_goals < away_goals:
                away_win += probability
            else:
                draw += probability
    total = home_win + draw + away_win
    return home_win / total, draw / total, away_win / total


def _localized_match_day(match_date: str) -> str:
    parsed = date.fromisoformat(match_date)
    weekdays = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
    months = (
        "janvier", "février", "mars", "avril", "mai", "juin",
        "juillet", "août", "septembre", "octobre", "novembre", "décembre",
    )
    return f"{weekdays[parsed.weekday()]} {parsed.day} {months[parsed.month - 1]} {parsed.year}"


def analyze_espn_fixture(match: dict[str, Any], model: dict[str, Any]) -> dict[str, Any]:
    league = model["leagues"].get(match.get("league_id", ""), {})
    home_features, home_matches = _team_features(
        match.get("home_team_id"), "home", league, model
    )
    away_features, away_matches = _team_features(
        match.get("away_team_id"), "away", league, model
    )
    home_coverage = _team_data_coverage(match.get("home_team_id"), "home", model)
    away_coverage = _team_data_coverage(match.get("away_team_id"), "away", model)
    home_window = home_coverage["window"]
    away_window = away_coverage["window"]
    team_feature_names = model.get("team_feature_names", [])
    match_context_names = model.get("match_context_feature_names", [])
    match_context = (
        _match_context_features(home_features, away_features, team_feature_names)
        if match_context_names
        else []
    )
    features = [
        *home_features,
        *away_features,
        *match_context,
        league.get("home", model["global_baseline"]["home"]),
        league.get("away", model["global_baseline"]["away"]),
    ]
    away_offset = len(home_features)
    feature_names = model.get("features", [])
    home_goals_for_index = (
        feature_names.index("home_goals_for_10")
        if "home_goals_for_10" in feature_names
        else 0
    )
    home_goals_against_index = (
        feature_names.index("home_goals_against_10")
        if "home_goals_against_10" in feature_names
        else 1
    )
    away_goals_for_index = (
        feature_names.index("away_goals_for_10")
        if "away_goals_for_10" in feature_names
        else away_offset
    )
    away_goals_against_index = (
        feature_names.index("away_goals_against_10")
        if "away_goals_against_10" in feature_names
        else away_offset + 1
    )
    league_home_goals = max(features[-2], 0.2)
    league_away_goals = max(features[-1], 0.2)
    poisson_home = max(
        0.2,
        min(
            4.5,
            features[home_goals_for_index]
            * features[away_goals_against_index]
            / league_home_goals,
        ),
    )
    poisson_away = max(
        0.2,
        min(
            4.5,
            features[away_goals_for_index]
            * features[home_goals_against_index]
            / league_away_goals,
        ),
    )
    expected_home = max(
        0.2,
        min(
            4.5,
            model["blend_weights"]["home"] * _predict_forest(model["forests"]["home"], features)
            + (1 - model["blend_weights"]["home"]) * poisson_home,
        ),
    )
    expected_away = max(
        0.2,
        min(
            4.5,
            model["blend_weights"]["away"] * _predict_forest(model["forests"]["away"], features)
            + (1 - model["blend_weights"]["away"]) * poisson_away,
        ),
    )

    expected_total = expected_home + expected_away
    probability_zero = math.exp(-expected_total)
    probability_one = probability_zero * expected_total
    probability_two = probability_one * expected_total / 2
    prob_over = max(0.0, min(1.0, 1 - probability_zero - probability_one - probability_two))
    prob_under = 1 - prob_over
    prob_btts = (1 - math.exp(-expected_home)) * (1 - math.exp(-expected_away))
    prob_home_win, prob_draw, prob_away_win = _one_x_two(expected_home, expected_away)

    entropy = -sum(
        probability * math.log(probability)
        for probability in (prob_home_win, prob_draw, prob_away_win)
        if probability > 0
    )
    coverage = (
        min(home_matches, home_window) / home_window
        + min(away_matches, away_window) / away_window
    ) / 2
    confidence = round(
        max(0.0, min(10.0, 10 * (1 - entropy / math.log(3)) * (0.5 + 0.5 * coverage))),
        1,
    )
    market_probabilities = {
        "prob_over_2_5": prob_over,
        "prob_under_2_5": prob_under,
        "prob_btts": prob_btts,
    }
    recommendation, recommendation_key = max(
        MARKETS,
        key=lambda market: market_probabilities[market[1]],
    )
    if market_probabilities[recommendation_key] < 0.6:
        recommendation = "No Bet"

    match_time = str(match.get("match_time", ""))
    try:
        hour = int(match_time[:2])
    except ValueError:
        hour = -1
    time_factor = (
        "Horaire non défini" if hour < 0
        else "Soirée - Ambiance électrique" if hour >= 20
        else "Fin d'après-midi - Bon timing" if hour >= 17
        else "Après-midi - Match classique" if hour >= 15
        else "Matinée - Match calme"
    )

    return {
        **match,
        "prob_under_2_5": round(prob_under, 2),
        "prob_over_2_5": round(prob_over, 2),
        "prob_btts": round(prob_btts, 2),
        "prob_home_win": round(prob_home_win, 2),
        "prob_draw": round(prob_draw, 2),
        "prob_away_win": round(prob_away_win, 2),
        "expected_home_goals": round(expected_home, 2),
        "expected_away_goals": round(expected_away, 2),
        "confidence": confidence,
        "bet": recommendation,
        "model_version": model["version"],
        "match_day": _localized_match_day(str(match["match_date"])),
        "time_factor": time_factor,
        "analysis_status": "ESPN_HYBRID_ML_POISSON",
        "recent_goal_stats": {
            "window": model.get("team_window", 10),
            "scope": "all_competitions",
            "home_team": _team_recent_goal_stats(match.get("home_team_id"), model),
            "away_team": _team_recent_goal_stats(match.get("away_team_id"), model),
        },
        "data_coverage": {
            "data_through": model.get("data_through"),
            "home_team": home_coverage,
            "away_team": away_coverage,
            "used_fallback": home_coverage["used_fallback"] or away_coverage["used_fallback"],
        },
    }
