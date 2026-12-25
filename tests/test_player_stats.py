import csv
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import api
from modules.espn_scraper import ESPNSoccerScraper
from modules.player_stats import parse_completed_match_stats, parse_season_roster
from modules.real_data_provider import RealDataProvider


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class PlayerStatsTests(unittest.TestCase):
    def test_schedule_scraper_preserves_espn_match_and_kickoff_ids(self):
        scraper = ESPNSoccerScraper()
        scraper.league_urls = {
            "Premier League": "https://www.espn.com/soccer/schedule/_/league/eng.1",
        }
        scoreboard = {
            "events": [{
                "id": "123",
                "date": "2026-12-26T12:30:00Z",
                "season": {"year": 2026},
                "competitions": [{
                    "competitors": [
                        {
                            "homeAway": "home",
                            "team": {"id": "1", "displayName": "Home Club"},
                        },
                        {
                            "homeAway": "away",
                            "team": {"id": "2", "displayName": "Away Club"},
                        },
                    ],
                }],
            }],
        }

        with patch.object(scraper.session, "get", return_value=FakeResponse(scoreboard)):
            match = scraper._get_structured_api_matches(1)[0]

        self.assertEqual(match["match_id"], "123")
        self.assertEqual(match["kickoff_utc"], "2026-12-26T12:30:00Z")

    def test_schedule_scraper_queries_only_the_selected_match_date(self):
        scraper = ESPNSoccerScraper()
        scraper.league_urls = {
            "Premier League": "https://www.espn.com/soccer/schedule/_/league/eng.1",
        }
        scoreboard = {
            "events": [{
                "id": "123",
                "date": "2026-12-28T12:30:00Z",
                "season": {"year": 2026},
                "status": {"type": {"name": "STATUS_SCHEDULED"}},
                "competitions": [{
                    "competitors": [
                        {
                            "homeAway": "home",
                            "team": {"id": "1", "displayName": "Home Club"},
                        },
                        {
                            "homeAway": "away",
                            "team": {"id": "2", "displayName": "Away Club"},
                        },
                    ],
                }],
            }],
        }

        with patch.object(
            scraper.session,
            "get",
            return_value=FakeResponse(scoreboard),
        ) as get:
            matches = scraper.expand_matches(100, "2026-12-28")

        self.assertEqual(get.call_count, 3)
        self.assertEqual(
            [call.args[0].split("dates=")[-1].split("&")[0] for call in get.call_args_list],
            ["20261227", "20261228", "20261229"],
        )
        self.assertEqual(matches[0]["match_date"], "2026-12-28")

    def test_real_data_provider_passes_selected_date_to_espn_scraper(self):
        fixture = {
            "home_team": "Home Club",
            "away_team": "Away Club",
            "match_date": "2026-12-28",
            "match_time": "12:30",
        }

        class FakeScraper:
            def _clean_team_name(self, value):
                return value

            def expand_matches(self, target_count, match_date):
                self.request = (target_count, match_date)
                return [fixture]

        provider = RealDataProvider()
        scraper = FakeScraper()
        provider.espn_scraper = scraper

        matches = provider.expand_matches(1000, match_date="2026-12-28")

        self.assertEqual(scraper.request, (1000, "2026-12-28"))
        self.assertEqual(matches[0]["match_date"], "2026-12-28")

    def test_parses_player_season_stats_from_team_roster(self):
        team = parse_season_roster({
            "athletes": [{
                "id": "player-1",
                "displayName": "A. Striker",
                "jersey": "9",
                "age": 25,
                "displayHeight": "6' 1\"",
                "displayWeight": "180 lbs",
                "citizenship": "France",
                "position": {"abbreviation": "F"},
                "statistics": {
                    "splits": {
                        "categories": [{
                            "stats": [
                                {"name": "appearances", "displayValue": "12"},
                                {"name": "subIns", "displayValue": "3"},
                                {"name": "totalGoals", "displayValue": "7"},
                                {"name": "foulsCommitted", "displayValue": "5"},
                                {"name": "foulsSuffered", "displayValue": "8"},
                                {"name": "goalsConceded", "displayValue": "2"},
                            ],
                        }],
                    },
                },
            }],
        }, "team-1", "Home Club")

        self.assertEqual(team["name"], "Home Club")
        self.assertEqual(team["players"][0]["name"], "A. Striker")
        self.assertEqual(team["players"][0]["age"], 25)
        self.assertEqual(team["players"][0]["height"], "6' 1\"")
        self.assertEqual(team["players"][0]["weight"], "180 lbs")
        self.assertEqual(team["players"][0]["nationality"], "France")
        self.assertEqual(team["players"][0]["stats"]["goals"], 7)
        self.assertEqual(team["players"][0]["stats"]["substitute_appearances"], 3)
        self.assertEqual(team["players"][0]["stats"]["fouls_committed"], 5)
        self.assertEqual(team["players"][0]["stats"]["fouls_suffered"], 8)
        self.assertEqual(team["players"][0]["stats"]["goals_conceded"], 2)
        self.assertEqual(team["players"][0]["stats"]["assists"], None)

    def test_parses_per_match_player_and_team_statistics(self):
        result = parse_completed_match_stats({
            "rosters": [{
                "homeAway": "home",
                "team": {"id": "team-1", "displayName": "Home Club"},
                "roster": [{
                    "athlete": {
                        "id": "player-1",
                        "displayName": "A. Striker",
                        "age": 25,
                        "displayHeight": "6' 1\"",
                        "displayWeight": "180 lbs",
                        "citizenship": "France",
                    },
                    "position": {"abbreviation": "F"},
                    "jersey": "9",
                    "stats": [
                        {"name": "subIns", "displayValue": "1"},
                        {"name": "totalGoals", "displayValue": "1"},
                        {"name": "shotsOnTarget", "displayValue": "2"},
                        {"name": "foulsCommitted", "displayValue": "2"},
                        {"name": "foulsSuffered", "displayValue": "3"},
                        {"name": "goalsConceded", "displayValue": "0"},
                    ],
                }],
            }],
            "boxscore": {
                "teams": [{
                    "homeAway": "home",
                    "team": {"id": "team-1"},
                    "statistics": [
                        {"name": "possessionPct", "displayValue": "62.5"},
                    ],
                }],
            },
        })

        self.assertEqual(result["home_team"]["players"][0]["stats"]["goals"], 1)
        self.assertEqual(result["home_team"]["players"][0]["age"], 25)
        self.assertEqual(result["home_team"]["players"][0]["stats"]["substitute_appearances"], 1)
        self.assertEqual(result["home_team"]["players"][0]["stats"]["fouls_committed"], 2)
        self.assertEqual(result["home_team"]["players"][0]["stats"]["fouls_suffered"], 3)
        self.assertEqual(result["home_team"]["players"][0]["stats"]["goals_conceded"], 0)
        self.assertEqual(result["home_team"]["stats"]["possession"], 62.5)
        self.assertEqual(result["away_team"]["players"], [])

    def test_local_api_returns_season_rosters_for_upcoming_match(self):
        kickoff = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        match = {
            "match_id": "123",
            "league_id": "eng.1",
            "home_team_id": "1",
            "away_team_id": "2",
            "home_team": "Home Club",
            "away_team": "Away Club",
            "kickoff_utc": kickoff,
        }
        roster = {"athletes": [{
            "id": "player-1",
            "displayName": "A. Striker",
            "statistics": {
                "splits": {
                    "categories": [{
                        "stats": [
                            {"name": "appearances", "displayValue": "4"},
                            {"name": "totalGoals", "displayValue": "2"},
                        ],
                    }],
                },
            },
        }]}

        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "matches.csv"
            with results_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=list(match))
                writer.writeheader()
                writer.writerow(match)

            with (
                patch.object(api, "_results_path", results_path),
                patch.object(api, "_player_stats_cache", {}),
                patch.object(api.requests, "get", side_effect=[
                    FakeResponse(roster),
                    FakeResponse(roster),
                ]) as get,
            ):
                result = api.get_match_player_stats("123")

        self.assertEqual(get.call_count, 2)
        self.assertEqual(result["mode"], "season")
        self.assertEqual(result["home_team"]["players"][0]["stats"]["goals"], 2)
        self.assertEqual(result["away_team"]["name"], "Away Club")

    def test_local_api_returns_individual_stats_for_played_match(self):
        kickoff = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        match = {
            "match_id": "456",
            "league_id": "eng.1",
            "home_team_id": "1",
            "away_team_id": "2",
            "home_team": "Home Club",
            "away_team": "Away Club",
            "kickoff_utc": kickoff,
        }
        summary = {
            "rosters": [{
                "homeAway": "home",
                "team": {"id": "1", "displayName": "Home Club"},
                "roster": [{
                    "athlete": {"id": "player-1", "displayName": "A. Striker"},
                    "stats": [{"name": "totalGoals", "displayValue": "1"}],
                }],
            }],
            "boxscore": {"teams": []},
        }

        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "matches.csv"
            with results_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(csv_file, fieldnames=list(match))
                writer.writeheader()
                writer.writerow(match)

            with (
                patch.object(api, "_results_path", results_path),
                patch.object(api, "_player_stats_cache", {}),
                patch.object(api.requests, "get", return_value=FakeResponse(summary)) as get,
            ):
                result = api.get_match_player_stats("456")

        self.assertEqual(get.call_count, 1)
        self.assertEqual(result["mode"], "match")
        self.assertEqual(result["home_team"]["players"][0]["stats"]["goals"], 1)

    def test_rejects_invalid_match_ids(self):
        with self.assertRaises(api.HTTPException) as exception:
            api.get_match_player_stats("not-an-id")

        self.assertEqual(exception.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
