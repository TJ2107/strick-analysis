import csv
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

import api


class WebApiTests(unittest.TestCase):
    def test_get_matches_returns_only_future_fixtures(self):
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "results.csv"
            with results_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(
                    csv_file,
                    fieldnames=["home_team", "away_team", "match_date", "match_time", "league"],
                )
                writer.writeheader()
                writer.writerows([
                    {"home_team": "Future FC", "away_team": "United", "match_date": tomorrow, "match_time": "TBD", "league": "League"},
                    {"home_team": "Past FC", "away_team": "City", "match_date": yesterday, "match_time": "20:00", "league": "League"},
                ])

            with patch.object(api, "_results_path", results_path):
                response = api.get_matches()

        self.assertEqual(response["count"], 1)
        self.assertEqual(response["matches"][0]["home_team"], "Future FC")

    def test_refresh_saves_analyzed_upcoming_matches(self):
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        fixture = {
            "home_team": "Future FC",
            "away_team": "United",
            "match_date": tomorrow,
            "match_time": "20:00",
            "league": "League",
            "status": "UPCOMING",
        }
        analysis = {
            **fixture,
            "confidence": 6.2,
            "prob_under_2_5": 0.4,
            "prob_over_2_5": 0.6,
            "prob_btts": 0.5,
            "bet": "No Bet",
        }

        class FakeProvider:
            def expand_matches(self, target_count):
                self.target_count = target_count
                return [fixture]

        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "results.csv"
            with (
                patch.object(api, "_results_path", results_path),
                patch.object(api, "RealDataProvider", FakeProvider),
                patch.object(api, "load_trained_model", return_value={"version": "test"}),
                patch.object(api, "analyze_espn_fixture", return_value=analysis),
            ):
                response = api.refresh_matches()
                saved_results = api._read_upcoming_results()

        self.assertEqual(response["count"], 1)
        self.assertEqual(saved_results[0]["home_team"], "Future FC")

    def test_refresh_keeps_existing_results_when_no_future_matches_exist(self):
        class EmptyProvider:
            def expand_matches(self, _target_count):
                return []

        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "results.csv"
            results_path.write_text("existing results", encoding="utf-8")
            with (
                patch.object(api, "_results_path", results_path),
                patch.object(api, "RealDataProvider", EmptyProvider),
                self.assertRaises(HTTPException) as raised,
            ):
                api.refresh_matches()

            self.assertEqual(raised.exception.status_code, 503)
            self.assertEqual(results_path.read_text(encoding="utf-8"), "existing results")

    def test_refresh_requires_the_trained_espn_model(self):
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        fixture = {
            "home_team": "Future FC",
            "away_team": "United",
            "match_date": tomorrow,
            "match_time": "20:00",
            "league": "League",
            "status": "UPCOMING",
        }

        class FutureProvider:
            def expand_matches(self, _target_count):
                return [fixture]

        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "results.csv"
            with (
                patch.object(api, "_results_path", results_path),
                patch.object(api, "RealDataProvider", FutureProvider),
                patch.object(api, "load_trained_model", side_effect=FileNotFoundError),
                self.assertRaises(HTTPException) as raised,
                self.assertLogs(level="ERROR"),
            ):
                api.refresh_matches()

        self.assertEqual(raised.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
