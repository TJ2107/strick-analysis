"""Normalize ESPN player and team statistics for match cards."""

import math
from typing import Any


PLAYER_STAT_FIELDS = {
    "appearances": "appearances",
    "substitute_appearances": "subIns",
    "goals": "totalGoals",
    "assists": "goalAssists",
    "shots": "totalShots",
    "shots_on_target": "shotsOnTarget",
    "fouls_committed": "foulsCommitted",
    "fouls_suffered": "foulsSuffered",
    "saves": "saves",
    "goals_conceded": "goalsConceded",
    "yellow_cards": "yellowCards",
    "red_cards": "redCards",
}

TEAM_STAT_FIELDS = {
    "possession": "possessionPct",
    "shots": "totalShots",
    "shots_on_target": "shotsOnTarget",
    "corners": "wonCorners",
    "fouls": "foulsCommitted",
    "accurate_passes": "accuratePasses",
    "total_passes": "totalPasses",
    "yellow_cards": "yellowCards",
    "red_cards": "redCards",
}


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        number = float(value.replace(",", "."))
        return number if math.isfinite(number) else None
    except ValueError:
        return None


def _stats_by_name(statistics: Any, fields: dict[str, str]) -> dict[str, float | None]:
    values = {
        str(item.get("name", "")).lower(): _number(
            item.get("value", item.get("displayValue"))
        )
        for item in statistics or []
        if isinstance(item, dict)
    } if isinstance(statistics, list) else {}
    return {
        key: values.get(source_name.lower())
        for key, source_name in fields.items()
    }


def _make_player(entry: dict[str, Any], statistics: Any) -> dict[str, Any] | None:
    if not isinstance(entry, dict):
        return None
    athlete = entry.get("athlete") or entry
    if not isinstance(athlete, dict):
        return None
    name = str(athlete.get("displayName") or athlete.get("fullName") or "").strip()
    if not name:
        return None
    stats = _stats_by_name(statistics, PLAYER_STAT_FIELDS)
    if stats["appearances"] == 0 or all(value is None for value in stats.values()):
        return None
    position = entry.get("position") or athlete.get("position") or {}
    return {
        "player_id": str(athlete.get("id") or ""),
        "name": name,
        "position": str(position.get("abbreviation") or ""),
        "jersey": str(entry.get("jersey") or athlete.get("jersey") or ""),
        "age": _number(athlete.get("age")),
        "height": str(athlete.get("displayHeight") or ""),
        "weight": str(athlete.get("displayWeight") or ""),
        "nationality": str(
            athlete.get("citizenship")
            or (athlete.get("citizenshipCountry") or {}).get("abbreviation")
            or ""
        ),
        "stats": stats,
    }


def _make_team(
    team: dict[str, Any] | None,
    players: list[dict[str, Any] | None],
    statistics: Any = None,
) -> dict[str, Any]:
    team = team if isinstance(team, dict) else {}
    return {
        "team_id": str(team.get("id") or ""),
        "name": str(team.get("displayName") or team.get("name") or "").strip(),
        "stats": _stats_by_name(statistics, TEAM_STAT_FIELDS) if statistics is not None else None,
        "players": [player for player in players if player],
    }


def parse_season_roster(
    payload: dict[str, Any],
    team_id: str,
    team_name: str,
) -> dict[str, Any]:
    athletes = payload.get("athletes")
    if not isinstance(athletes, list):
        raise ValueError("ESPN returned an invalid team roster.")

    players = []
    for athlete in athletes:
        categories = (
            athlete.get("statistics", {})
            .get("splits", {})
            .get("categories", [])
            if isinstance(athlete, dict)
            else []
        )
        statistics = [
            stat
            for category in categories if isinstance(category, dict)
            for stat in (category.get("stats") or [])
            if isinstance(stat, dict)
        ] if isinstance(categories, list) else []
        players.append(_make_player(athlete, statistics))

    return _make_team(
        {"id": team_id, "displayName": team_name},
        players,
    )


def parse_completed_match_stats(summary: dict[str, Any]) -> dict[str, Any]:
    roster_groups = summary.get("rosters")
    raw_teams = (summary.get("boxscore") or {}).get("teams")
    roster_groups = roster_groups if isinstance(roster_groups, list) else []
    raw_teams = raw_teams if isinstance(raw_teams, list) else []
    if not roster_groups and not raw_teams:
        raise ValueError("ESPN returned no match or player statistics.")

    def team_for_side(side: str) -> dict[str, Any]:
        roster_group = next(
            (
                group for group in roster_groups
                if isinstance(group, dict) and group.get("homeAway") == side
            ),
            {},
        )
        roster_team = roster_group.get("team") or {}
        raw_team = next(
            (
                item for item in raw_teams
                if isinstance(item, dict) and (
                    item.get("homeAway") == side
                or (
                    roster_team.get("id")
                    and str(item.get("team", {}).get("id") or "")
                    == str(roster_team["id"])
                )
                )
            ),
            {},
        )
        roster = roster_group.get("roster") or []
        players = [
            _make_player(entry, entry.get("stats"))
            for entry in roster
            if isinstance(entry, dict)
        ] if isinstance(roster, list) else []
        return _make_team(
            roster_team or raw_team.get("team"),
            players,
            raw_team.get("statistics"),
        )

    return {
        "home_team": team_for_side("home"),
        "away_team": team_for_side("away"),
    }
