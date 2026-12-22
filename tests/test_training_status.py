import unittest

from scripts.write_model_training_status import build_training_status


class TrainingStatusTests(unittest.TestCase):
    def test_success_status_includes_new_model_metadata(self):
        status = build_training_status(
            "success",
            {
                "version": "espn-hybrid-test-v3",
                "data_through": "2026-12-22",
                "training_matches": 80000,
                "training_seasons": [2023, 2024, 2025, 2026],
            },
            {
                "calendar_years": [2022, 2023, 2024, 2025, 2026],
                "refreshed_calendar_years": [2025, 2026],
                "failed_scoreboards": [{"league_id": "eng.1"}],
                "completed_matches_by_season": {"2026": 12000},
            },
        )

        self.assertEqual(status["status"], "success")
        self.assertEqual(status["model_version"], "espn-hybrid-test-v3")
        self.assertEqual(status["data_through"], "2026-12-22")
        self.assertEqual(status["training_matches"], 80000)
        self.assertEqual(status["data_collection"]["training_seasons"], [2023, 2024, 2025, 2026])
        self.assertEqual(status["data_collection"]["refreshed_calendar_years"], [2025, 2026])
        self.assertEqual(status["data_collection"]["failed_scoreboards"], 1)
        self.assertEqual(
            status["data_collection"]["completed_matches_by_season"],
            {"2026": 12000},
        )
        self.assertTrue(str(status["completed_at"]).endswith("+00:00"))

    def test_failure_status_does_not_claim_a_new_model(self):
        status = build_training_status("failure")

        self.assertEqual(status["status"], "failure")
        self.assertIsNone(status["model_version"])
        self.assertIsNone(status["data_through"])
        self.assertIsNone(status["training_matches"])
        self.assertIsNone(status["data_collection"])
        self.assertIn("GitHub Actions", str(status["message"]))


if __name__ == "__main__":
    unittest.main()
