import csv
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException

import api


class WebApiTests(unittest.TestCase):
    def test_history_syncs_final_scores_and_calculates_forecast_metrics(self):
        match_date = (date.today() - timedelta(days=1)).isoformat()
        history = [
            {
                "match_id": "final-home",
                "league_id": "eng.1",
                "match_date": match_date,
                "kickoff_utc": f"{match_date}T18:00:00Z",
                "prob_home_win": 0.7,
                "prob_draw": 0.2,
                "prob_away_win": 0.1,
                "prob_over_2_5": 0.65,
                "prob_btts": 0.7,
                "model_version": "test-v1",
                "bet": "Original forecast",
            },
            {
                "match_id": "final-away",
                "league_id": "eng.1",
                "match_date": match_date,
                "kickoff_utc": f"{match_date}T20:00:00Z",
                "prob_home_win": 0.2,
                "prob_draw": 0.3,
                "prob_away_win": 0.5,
                "prob_over_2_5": 0.35,
                "prob_btts": 0.55,
                "model_version": "test-v1",
            },
        ]

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "events": [
                        {
                            "id": "final-home",
                            "status": {"type": {"name": "STATUS_FULL_TIME", "completed": True}},
                            "competitions": [{
                                "competitors": [
                                    {"homeAway": "home", "score": "2"},
                                    {"homeAway": "away", "score": "1"},
                                ],
                            }],
                        },
                        {
                            "id": "final-away",
                            "status": {"type": {"name": "STATUS_FULL_TIME", "completed": True}},
                            "competitions": [{
                                "competitors": [
                                    {"homeAway": "away", "score": "1"},
                                    {"homeAway": "home", "score": "0"},
                                ],
                            }],
                        },
                    ],
                }

        with patch.object(api.requests, "get", return_value=FakeResponse()) as get:
            updated, sync = api._sync_archived_match_results(history)
        metrics = api._calculate_prediction_metrics(updated)

        self.assertEqual(get.call_count, 1)
        self.assertEqual(sync["checked"], 2)
        self.assertEqual(sync["completed"], 2)
        self.assertEqual(updated[0]["home_score"], 2)
        self.assertEqual(updated[0]["away_score"], 1)
        self.assertEqual(updated[0]["bet"], "Original forecast")
        self.assertEqual(metrics["completed_count"], 2)
        self.assertAlmostEqual(metrics["models"][0]["brier_1x2"], 0.26)
        self.assertAlmostEqual(metrics["models"][0]["brier_over_2_5"], 0.1225)
        self.assertAlmostEqual(metrics["models"][0]["brier_btts"], 0.19625)
        self.assertEqual(len(metrics["models"][0]["calibration_over_2_5"]), 2)
        competition = metrics["competition_metrics"][0]
        self.assertEqual(competition["comparison_count"], 0)
        self.assertEqual(competition["minimum_history_matches"], 20)

    def test_competition_baseline_uses_only_prior_archive_results(self):
        history = []
        for index in range(20):
            kickoff = datetime(2026, 1, 1, 18, tzinfo=timezone.utc) + timedelta(days=index)
            history.append({
                "match_id": f"prior-{index}",
                "league_id": "eng.1",
                "league": "Premier League",
                "kickoff_utc": kickoff.isoformat(),
                "result_status": "FINAL",
                "home_score": 1,
                "away_score": 0,
                "model_version": "old-v1",
                "prob_home_win": 0.5,
                "prob_draw": 0.3,
                "prob_away_win": 0.2,
                "prob_over_2_5": 0.5,
                "prob_btts": 0.5,
            })

        same_kickoff = datetime(2026, 2, 1, 18, tzinfo=timezone.utc).isoformat()
        for match_id, home_score, away_score in (
            ("target-home", 3, 0),
            ("target-away", 0, 5),
        ):
            history.append({
                "match_id": match_id,
                "league_id": "eng.1",
                "league": "Premier League",
                "kickoff_utc": same_kickoff,
                "result_status": "FINAL",
                "home_score": home_score,
                "away_score": away_score,
                "model_version": "new-v2",
                "prob_home_win": 0.45,
                "prob_draw": 0.3,
                "prob_away_win": 0.25,
                "prob_over_2_5": 0.55,
                "prob_btts": 0.5,
            })

        metrics = api._calculate_prediction_metrics(history)
        comparison = next(
            item for item in metrics["competition_metrics"]
            if item["model_version"] == "new-v2"
        )

        self.assertEqual(metrics["models"][0]["model_version"], "new-v2")
        self.assertEqual(comparison["completed_count"], 2)
        self.assertEqual(comparison["comparison_count"], 2)
        self.assertAlmostEqual(comparison["league_average"]["average_home_goals"], 1.0)
        self.assertAlmostEqual(comparison["league_average"]["average_away_goals"], 0.0)
        self.assertEqual(comparison["model"]["brier_1x2_count"], 2)
        self.assertIsNotNone(comparison["league_average"]["brier_1x2"])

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

    def test_history_archives_past_predictions_and_deduplicates_them(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        past_match = {
            "match_id": "past-1",
            "home_team": "Past FC",
            "away_team": "City",
            "match_date": yesterday,
            "match_time": "18:00",
            "kickoff_utc": f"{yesterday}T18:00:00Z",
            "league": "League",
            "bet": "BTTS",
            "prob_btts": 0.67,
            "status": "UPCOMING",
        }
        future_match = {
            "match_id": "future-1",
            "home_team": "Future FC",
            "away_team": "United",
            "match_date": tomorrow,
            "match_time": "20:00",
            "kickoff_utc": f"{tomorrow}T20:00:00Z",
            "league": "League",
            "bet": "No Bet",
            "status": "UPCOMING",
        }
        cancelled_match = {
            **past_match,
            "match_id": "cancelled-1",
            "home_team": "Cancelled FC",
            "status": "CANCELLED",
        }

        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "results.csv"
            with results_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(
                    csv_file,
                    fieldnames=list(past_match),
                )
                writer.writeheader()
                writer.writerows([past_match, future_match, cancelled_match])

            with patch.object(api, "_results_path", results_path):
                first_response = api.get_match_history()
                second_response = api.get_match_history()
                saved_upcoming = api.get_matches()
                saved_history = api._read_match_file(api._history_path())

        self.assertEqual(first_response["count"], 1)
        self.assertEqual(second_response["count"], 1)
        self.assertEqual(saved_history[0]["bet"], "BTTS")
        self.assertEqual(saved_history[0]["prob_btts"], 0.67)
        self.assertEqual(saved_upcoming["count"], 1)
        self.assertEqual(saved_upcoming["matches"][0]["home_team"], "Future FC")

    def test_refresh_archives_expired_predictions_before_replacing_upcoming_results(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        previous_prediction = {
            "match_id": "past-2",
            "home_team": "Past FC",
            "away_team": "City",
            "match_date": yesterday,
            "match_time": "18:00",
            "kickoff_utc": f"{yesterday}T18:00:00Z",
            "league": "League",
            "bet": "1N2 domicile",
            "status": "UPCOMING",
        }
        fixture = {
            "home_team": "Future FC",
            "away_team": "United",
            "match_date": tomorrow,
            "match_time": "20:00",
            "league": "League",
            "status": "UPCOMING",
        }
        analysis = {**fixture, "confidence": 6.2, "bet": "No Bet"}

        class FakeProvider:
            def expand_matches(self, _target_count):
                return [fixture]

        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "results.csv"
            with results_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(
                    csv_file,
                    fieldnames=list(previous_prediction),
                )
                writer.writeheader()
                writer.writerow(previous_prediction)

            with (
                patch.object(api, "_results_path", results_path),
                patch.object(api, "RealDataProvider", FakeProvider),
                patch.object(api, "load_trained_model", return_value={"version": "test"}),
                patch.object(api, "analyze_espn_fixture", return_value=analysis),
            ):
                response = api.refresh_matches()
                history = api.get_match_history()

        self.assertEqual(response["count"], 1)
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["matches"][0]["bet"], "1N2 domicile")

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

    def test_refresh_analyzes_a_selected_date_without_replacing_saved_matches(self):
        selected_date = (date.today() + timedelta(days=3)).isoformat()
        fixture = {
            "home_team": "Date FC",
            "away_team": "Calendar United",
            "match_date": selected_date,
            "match_time": "20:00",
            "league": "League",
            "status": "UPCOMING",
        }
        analysis = {**fixture, "confidence": 6.2, "bet": "No Bet"}

        class FakeProvider:
            def expand_matches(self, _target_count, match_date=None):
                self.match_date = match_date
                return [fixture]

        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "results.csv"
            results_path.write_text("existing results", encoding="utf-8")
            with (
                patch.object(api, "_results_path", results_path),
                patch.object(api, "RealDataProvider", FakeProvider),
                patch.object(api, "load_trained_model", return_value={"version": "test"}),
                patch.object(api, "analyze_espn_fixture", return_value=analysis),
            ):
                response = api.refresh_matches(match_date=selected_date)

            self.assertEqual(results_path.read_text(encoding="utf-8"), "existing results")

        self.assertEqual(response["count"], 1)
        self.assertEqual(response["matches"][0]["match_date"], selected_date)

    def test_refresh_accepts_empty_results_for_a_selected_date(self):
        class EmptyProvider:
            def expand_matches(self, _target_count, match_date=None):
                return []

        selected_date = (date.today() + timedelta(days=3)).isoformat()
        with (
            patch.object(api, "RealDataProvider", EmptyProvider),
            patch.object(api, "load_trained_model", side_effect=AssertionError),
        ):
            response = api.refresh_matches(match_date=selected_date)

        self.assertEqual(response["matches"], [])
        self.assertEqual(response["count"], 0)

    def test_refresh_rejects_an_invalid_selected_date(self):
        with self.assertRaises(HTTPException) as raised:
            api.refresh_matches(match_date="2026-02-30")

        self.assertEqual(raised.exception.status_code, 400)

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
