import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from scripts.collect_player_snapshots import (
    PLAYER_FEATURE_KEYS,
    _completed_score,
    _event_fixture,
    _poisson_probabilities,
    _team_player_features,
    _temporal_split,
    _valid_labeled_snapshot,
    evaluate_player_model,
)


class PlayerSnapshotValidationTests(unittest.TestCase):
    def test_builds_fixture_identity_and_kickoff_from_espn_event(self):
        fixture = _event_fixture({
            "id": "12345",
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
        }, "eng.1")

        self.assertEqual(fixture["match_id"], "12345")
        self.assertEqual(fixture["kickoff_utc"], "2026-12-26T12:30:00+00:00")
        self.assertEqual(fixture["home_team_id"], "1")
        self.assertIsNone(_event_fixture({"id": "bad"}, "eng.1"))

    def test_only_final_scoreboards_add_labels(self):
        self.assertEqual(
            _completed_score({
                "status": {"type": {"name": "STATUS_SCHEDULED", "completed": False}},
            }),
            ("UPCOMING", None, None),
        )
        self.assertEqual(
            _completed_score({
                "status": {"type": {"name": "STATUS_FINAL", "completed": True}},
                "competitions": [{
                    "competitors": [
                        {"homeAway": "home", "score": "2"},
                        {"homeAway": "away", "score": "1"},
                    ],
                }],
            }),
            ("FINAL", 2, 1),
        )

    def test_player_features_normalize_cumulative_stats_by_prior_team_matches(self):
        features = _team_player_features({
            "players": [
                {"stats": {"appearances": 10, "goals": 4, "shots": 20}},
                {"stats": {"appearances": 5, "goals": 2, "shots": None}},
                {"stats": {"appearances": 0, "goals": 9, "shots": 30}},
            ],
        }, team_matches=5)

        self.assertEqual(features["players_used"], 2)
        self.assertEqual(features["appearances_per_team_match"], 3)
        self.assertEqual(features["goals_per_team_match"], 1.2)
        self.assertEqual(features["shots_per_team_match"], 4)
        self.assertEqual(features["shots_coverage"], 0.5)

    def test_temporal_holdout_does_not_split_matches_with_same_kickoff(self):
        rows = [
            {"match_id": str(index), "kickoff_utc": f"2026-01-{day:02d}T12:00:00Z"}
            for index, day in enumerate((1, 2, 2, 3, 4))
        ]

        training, holdout = _temporal_split(rows)

        self.assertEqual({row["kickoff_utc"] for row in training} & {
            row["kickoff_utc"] for row in holdout
        }, set())
        self.assertLess(max(row["kickoff_utc"] for row in training), min(
            row["kickoff_utc"] for row in holdout
        ))

    def test_excludes_snapshot_captured_at_or_after_kickoff(self):
        player_features = {key: 1.0 for key in PLAYER_FEATURE_KEYS}
        snapshot = {
            "status": "FINAL",
            "kickoff_utc": "2026-01-02T12:00:00Z",
            "captured_at": "2026-01-02T12:00:00Z",
            "home_score": 1,
            "away_score": 0,
            "baseline_forecast": {
                "expected_home_goals": 1.2,
                "expected_away_goals": 0.8,
                "prob_home_win": 0.4,
                "prob_draw": 0.3,
                "prob_away_win": 0.3,
                "prob_over_2_5": 0.45,
                "prob_btts": 0.5,
            },
            "home_player_features": player_features,
            "away_player_features": player_features,
        }

        self.assertFalse(_valid_labeled_snapshot(snapshot))
        snapshot["captured_at"] = "2026-01-02T11:59:00Z"
        self.assertTrue(_valid_labeled_snapshot(snapshot))
        snapshot["captured_at"] = "2026-01-02T12:00:00Z"
        self.assertEqual(
            evaluate_player_model({"1": snapshot})["status"],
            "collecting",
        )

    def test_poisson_market_probabilities_are_bounded(self):
        probabilities = _poisson_probabilities(1.4, 0.9)

        self.assertAlmostEqual(
            probabilities["prob_home_win"]
            + probabilities["prob_draw"]
            + probabilities["prob_away_win"],
            1.0,
        )
        self.assertTrue(all(0 <= value <= 1 for value in probabilities.values()))

    def test_candidate_is_evaluated_on_a_later_temporal_holdout(self):
        snapshots = {}
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for index in range(40):
            kickoff = start + timedelta(days=index)
            player_features = {
                key: float(index % 4 + 1)
                for key in PLAYER_FEATURE_KEYS
            }
            snapshots[str(index)] = {
                "match_id": str(index),
                "status": "FINAL",
                "kickoff_utc": kickoff.isoformat(),
                "captured_at": (kickoff - timedelta(hours=2)).isoformat(),
                "home_score": index % 4,
                "away_score": (index + 1) % 3,
                "baseline_forecast": {
                    "expected_home_goals": 1.1,
                    "expected_away_goals": 1.0,
                    "prob_home_win": 0.4,
                    "prob_draw": 0.3,
                    "prob_away_win": 0.3,
                    "prob_over_2_5": 0.45,
                    "prob_btts": 0.5,
                },
                "home_player_features": player_features,
                "away_player_features": player_features,
            }

        with (
            patch("scripts.collect_player_snapshots.MIN_TRAINING_MATCHES", 20),
            patch("scripts.collect_player_snapshots.MIN_HOLDOUT_MATCHES", 10),
        ):
            report = evaluate_player_model(snapshots)

        self.assertEqual(report["status"], "evaluated")
        self.assertEqual(report["training_matches"] + report["holdout_matches"], 40)
        self.assertEqual(report["player_candidate"]["matches"], report["holdout_matches"])
        self.assertIn("goal_mae", report["baseline"])


if __name__ == "__main__":
    unittest.main()
