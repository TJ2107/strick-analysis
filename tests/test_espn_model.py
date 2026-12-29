import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import numpy as np

from modules.espn_model import analyze_espn_fixture, load_trained_model
from scripts.train_espn_model import (
    FEATURE_NAMES,
    TRAINING_SEASONS,
    TRAINING_START_SEASON,
    MATCH_CONTEXT_FEATURE_NAMES,
    TEAM_FEATURE_NAMES,
    TEAM_FEATURE_WINDOWS,
    TEAM_WINDOW,
    TEAM_HISTORY_WINDOW,
    DEFAULT_RECENT_FORM_DECAY,
    _event_to_match,
    _market_brier_score,
    _poisson_baseline,
    _scoreboard_path,
    _select_blend_weights,
    build_training_data,
    collect_matches,
)


def _match(
    event_id: str,
    kickoff: str,
    home_id: str,
    away_id: str,
    home_goals: int,
    away_goals: int,
    season_year: int = 2023,
) -> dict:
    return {
        "event_id": event_id,
        "league_id": "eng.1",
        "season_year": season_year,
        "kickoff": kickoff,
        "home_team_id": home_id,
        "away_team_id": away_id,
        "home_goals": home_goals,
        "away_goals": away_goals,
        "home_stats": {
            "possession": 52.5,
            "shots_on_target": 5.0,
            "total_shots": 12.0,
            "shot_assists": 3.0,
            "fouls": 10.0,
        },
        "away_stats": {
            "possession": 47.5,
            "shots_on_target": 3.0,
            "total_shots": 8.0,
            "shot_assists": 2.0,
            "fouls": 13.0,
        },
    }


class EspnModelTests(unittest.TestCase):
    def test_exported_worker_model_is_loadable_by_the_local_api(self):
        model = load_trained_model()

        self.assertEqual(model["training_seasons"][0], TRAINING_START_SEASON)
        self.assertEqual(
            model["training_seasons"],
            sorted(set(model["training_seasons"])),
        )
        self.assertGreater(model["training_matches"], 100)
        self.assertEqual(set(model["blend_weights"]), {"home", "away"})
        self.assertTrue(model["forests"]["home"])
        self.assertTrue(model["forests"]["away"])
        self.assertEqual(model["team_window"], TEAM_WINDOW)
        self.assertEqual(model["team_history_window"], TEAM_HISTORY_WINDOW)
        self.assertEqual(model["team_feature_windows"], list(TEAM_FEATURE_WINDOWS))
        self.assertEqual(model["team_feature_count"], len(TEAM_FEATURE_NAMES))
        self.assertEqual(model["recent_form_decay"], DEFAULT_RECENT_FORM_DECAY)
        self.assertEqual(
            model["match_context_feature_names"],
            list(MATCH_CONTEXT_FEATURE_NAMES),
        )
        self.assertIn("recent_goal_stats", next(iter(model["teams"].values())))

    def test_default_training_seasons_include_the_current_utc_season(self):
        current_year = datetime.now(timezone.utc).year

        self.assertEqual(TRAINING_SEASONS[0], TRAINING_START_SEASON)
        self.assertEqual(TRAINING_SEASONS[-1], current_year)
        self.assertEqual(
            TRAINING_SEASONS,
            tuple(range(TRAINING_START_SEASON, current_year + 1)),
        )

    def test_collection_refreshes_only_requested_recent_calendar_years(self):
        refresh_flags = {}

        def fake_fetch(league_id, calendar_year, refresh_cache):
            refresh_flags[calendar_year] = refresh_cache
            return league_id, calendar_year, [], None

        with patch("scripts.train_espn_model._fetch_scoreboard", side_effect=fake_fetch):
            collect_matches(
                ["eng.1"],
                range(2025, 2027),
                max_workers=1,
                refresh_cache=False,
                refresh_calendar_years={2026},
            )

        self.assertEqual(refresh_flags, {2025: False, 2026: True})

    def test_collection_converts_scoreboards_incrementally_and_deduplicates_events(self):
        def event(event_id: str) -> dict:
            return {
                "id": event_id,
                "date": "2025-01-01T17:30Z",
                "season": {"year": 2024},
                "status": {"type": {"name": "STATUS_FINAL", "completed": True}},
                "competitions": [{
                    "competitors": [
                        {
                            "homeAway": "home",
                            "score": "2",
                            "team": {"id": "101", "displayName": "Home FC"},
                        },
                        {
                            "homeAway": "away",
                            "score": "1",
                            "team": {"id": "202", "displayName": "Away FC"},
                        },
                    ],
                }],
            }

        def fake_fetch(league_id, calendar_year, refresh_cache):
            return league_id, calendar_year, [event("same"), event(league_id)], None

        with patch("scripts.train_espn_model._fetch_scoreboard", side_effect=fake_fetch):
            matches, errors = collect_matches(
                ["eng.1", "esp.1"],
                range(2025, 2026),
                max_workers=1,
                refresh_cache=False,
            )

        self.assertEqual(errors, [])
        self.assertEqual({match["event_id"] for match in matches}, {"same", "eng.1", "esp.1"})

    def test_extracts_finished_espn_scores_team_ids_and_match_statistics(self):
        event = {
            "id": "match-1",
            "date": "2025-01-01T17:30Z",
            "season": {"year": 2024},
            "status": {"type": {"name": "STATUS_FINAL", "completed": True}},
            "competitions": [{
                "competitors": [
                    {
                        "homeAway": "home",
                        "score": "2",
                        "team": {"id": "101", "displayName": "Home FC"},
                        "statistics": [
                            {"name": "possessionPct", "displayValue": "52.5"},
                            {"name": "shotsOnTarget", "displayValue": "5"},
                            {"name": "totalShots", "displayValue": "12"},
                            {"name": "shotAssists", "displayValue": "3"},
                            {"name": "foulsCommitted", "displayValue": "10"},
                            {"name": "expectedGoals", "displayValue": "1.8"},
                        ],
                    },
                    {
                        "homeAway": "away",
                        "score": "1",
                        "team": {"id": "202", "displayName": "Away FC"},
                        "statistics": [],
                    },
                ],
            }],
        }

        match = _event_to_match(event, "eng.1")

        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match["home_team_id"], "101")
        self.assertEqual(match["away_team_id"], "202")
        self.assertEqual(match["home_goals"], 2)
        self.assertEqual(match["home_stats"]["possession"], 52.5)
        self.assertEqual(match["home_stats"]["shots_on_target"], 5)
        self.assertEqual(match["home_stats"]["shot_assists"], 3)
        self.assertEqual(match["home_stats"]["xg"], 1.8)
        self.assertIsNone(match["away_stats"]["possession"])

    def test_pre_match_features_exclude_matches_with_the_same_kickoff_time(self):
        matches = [
            _match("first", "2023-08-01T12:00:00+00:00", "1", "2", 2, 0),
            _match("same-time", "2023-08-01T12:00:00+00:00", "2", "3", 3, 1),
            _match("later", "2023-08-08T12:00:00+00:00", "1", "2", 1, 1),
        ]

        rows, _ = build_training_data(matches)

        home_index = TEAM_FEATURE_NAMES.index("goals_for_10")
        self.assertEqual(rows[0]["features"][home_index], 1.45)
        self.assertEqual(rows[1]["features"][home_index], 1.45)
        self.assertEqual(rows[2]["features"][home_index], 2)
        self.assertEqual(
            rows[2]["features"][TEAM_FEATURE_NAMES.index("goals_against_10")],
            0,
        )
        self.assertEqual(
            rows[2]["features"][TEAM_FEATURE_NAMES.index("possession_10")],
            52.5,
        )

    def test_features_use_recent_venue_splits_and_pre_match_opponent_rating(self):
        matches = [
            _match(
                f"match-{index}",
                f"2023-08-{index:02d}T12:00:00+00:00",
                "team",
                f"opponent-{index}",
                2,
                0,
            )
            for index in range(1, 12)
        ]

        rows, state = build_training_data(matches)

        self.assertEqual(TEAM_WINDOW, 10)
        self.assertEqual(
            len(FEATURE_NAMES),
            2 * len(TEAM_FEATURE_NAMES) + len(MATCH_CONTEXT_FEATURE_NAMES) + 2,
        )
        self.assertEqual(
            rows[-1]["features"][TEAM_FEATURE_NAMES.index("goals_for_10")],
            2,
        )
        self.assertEqual(
            rows[-1]["features"][TEAM_FEATURE_NAMES.index("venue_goals_for_10")],
            2,
        )
        self.assertGreater(
            rows[-1]["features"][TEAM_FEATURE_NAMES.index("elo_rating")],
            1500,
        )
        self.assertEqual(state["teams"]["team"]["home_matches"], 11)
        self.assertEqual(state["teams"]["team"]["complete_stats_matches"], 11)
        self.assertEqual(
            len(state["teams"]["team"]["home_stats"]),
            len(TEAM_FEATURE_NAMES),
        )
        self.assertEqual(
            len(state["teams"]["team"]["away_stats"]),
            len(TEAM_FEATURE_NAMES),
        )
        self.assertEqual(state["teams"]["team"]["data_through"], "2023-08-11")

    def test_recent_form_ewma_and_signed_trends_use_only_prior_matches(self):
        matches = []
        for index in range(6):
            match = _match(
                f"form-{index}",
                f"2023-08-{index + 1:02d}T12:00:00+00:00",
                "team",
                f"opponent-{index}",
                index,
                4 - index if index < 5 else 3,
            )
            match["home_stats"]["shots_on_target"] = float(index)
            matches.append(match)

        rows, _ = build_training_data(matches, recent_form_decay=0.55)
        features = rows[-1]["features"]
        recent_goals_for = [0, 1, 2, 3, 4]
        weights = [0.55**age for age in range(4, -1, -1)]
        expected_ewma = sum(
            value * weight for value, weight in zip(recent_goals_for, weights)
        ) / sum(weights)

        self.assertAlmostEqual(
            features[TEAM_FEATURE_NAMES.index("ewma_goals_for_5")],
            expected_ewma,
        )
        self.assertGreater(features[TEAM_FEATURE_NAMES.index("trend_goals_for_5")], 0)
        self.assertGreater(
            features[TEAM_FEATURE_NAMES.index("trend_goals_against_5")],
            0,
        )
        self.assertGreater(
            features[TEAM_FEATURE_NAMES.index("trend_shots_on_target_5")],
            0,
        )
        self.assertGreater(
            features[TEAM_FEATURE_NAMES.index("trend_goal_difference_10")],
            0,
        )

    def test_recent_form_decay_is_configurable_and_validated(self):
        matches = [
            _match(
                f"decay-{index}",
                f"2023-08-{index + 1:02d}T12:00:00+00:00",
                "team",
                f"opponent-{index}",
                index,
                0,
            )
            for index in range(6)
        ]

        weighted_rows, _ = build_training_data(matches, recent_form_decay=0.55)
        uniform_rows, _ = build_training_data(matches, recent_form_decay=1.0)
        feature_index = TEAM_FEATURE_NAMES.index("ewma_goals_for_5")

        self.assertGreater(
            weighted_rows[-1]["features"][feature_index],
            uniform_rows[-1]["features"][feature_index],
        )
        with self.assertRaises(ValueError):
            build_training_data(matches, recent_form_decay=0)

    def test_missing_xg_is_not_replaced_with_goal_estimates(self):
        matches = [
            _match("prior", "2023-07-01T12:00:00+00:00", "team", "opponent", 2, 1),
            _match("target", "2023-07-08T12:00:00+00:00", "team", "next-opponent", 0, 0),
        ]

        rows, _ = build_training_data(matches)
        features = rows[-1]["features"]

        for feature in (
            "xg_for_5",
            "xg_against_5",
            "schedule_opponent_xg_for_5",
            "schedule_opponent_xg_against_5",
            "schedule_opponent_xg_matches_5",
        ):
            with self.subTest(feature=feature):
                self.assertEqual(features[TEAM_FEATURE_NAMES.index(feature)], 0)

    def test_match_context_uses_pre_match_opponent_form_and_elo(self):
        matches = [
            _match("win-1", "2023-07-01T12:00:00+00:00", "strong", "weak-1", 3, 0),
            _match("win-2", "2023-07-08T12:00:00+00:00", "strong", "weak-2", 3, 0),
            _match("home-prior", "2023-07-15T12:00:00+00:00", "home", "strong", 2, 1),
            _match("away-prior", "2023-07-22T12:00:00+00:00", "weak-3", "away", 1, 0),
            _match("target", "2023-07-29T12:00:00+00:00", "home", "away", 0, 0),
        ]
        matches[0]["home_stats"]["xg"] = 2.8
        matches[0]["away_stats"]["xg"] = 0.3
        matches[1]["home_stats"]["xg"] = 2.6
        matches[1]["away_stats"]["xg"] = 0.2
        matches[0]["away_stats"]["shots_on_target"] = 7.0
        matches[1]["away_stats"]["shots_on_target"] = 8.0
        matches[2]["away_stats"]["shots_on_target"] = 7.0
        rows, state = build_training_data(matches)
        target = rows[-1]["features"]
        context_start = 2 * len(TEAM_FEATURE_NAMES)
        context = dict(zip(
            MATCH_CONTEXT_FEATURE_NAMES,
            target[context_start:context_start + len(MATCH_CONTEXT_FEATURE_NAMES)],
        ))

        self.assertGreater(context["home_minus_away_elo"], 0)
        self.assertEqual(
            context["home_attack_minus_away_defense_10"],
            target[TEAM_FEATURE_NAMES.index("goals_for_10")]
            - target[len(TEAM_FEATURE_NAMES) + TEAM_FEATURE_NAMES.index("goals_against_10")],
        )
        self.assertGreater(
            target[TEAM_FEATURE_NAMES.index("schedule_opponent_goals_for_5")],
            1.45,
        )
        self.assertGreater(
            target[TEAM_FEATURE_NAMES.index("schedule_opponent_shots_on_target_against_5")],
            4,
        )
        self.assertGreater(
            target[TEAM_FEATURE_NAMES.index("schedule_opponent_xg_matches_5")],
            0,
        )
        home_history = state["teams"]["home"]["recent_matches"][-2]
        self.assertAlmostEqual(home_history["opponent_xg_for_10"], 2.7)
        self.assertGreater(home_history["opponent_elo_rating"], 1500)

    def test_history_retains_twenty_ordered_matches_and_opponent_ratings(self):
        matches = [
            _match("rating-match", "2023-08-01T12:00:00+00:00", "opponent-1", "other", 5, 0),
        ]
        matches.extend(
            _match(
                f"match-{index}",
                f"2023-08-{index + 1:02d}T12:00:00+00:00",
                "team",
                f"opponent-{index}",
                index % 4,
                1,
            )
            for index in range(1, 23)
        )

        rows, state = build_training_data(matches)
        recent = state["teams"]["team"]["recent_matches"]

        self.assertEqual(len(recent), TEAM_HISTORY_WINDOW)
        self.assertEqual(
            [item["event_id"] for item in recent],
            [f"match-{index}" for index in range(3, 23)],
        )
        self.assertEqual(recent[-1]["opponent_id"], "opponent-22")
        self.assertEqual(recent[-1]["goals_for"], 2)
        self.assertEqual(recent[-1]["goals_against"], 1)
        self.assertEqual(recent[-1]["shots_on_target"], 5.0)
        self.assertEqual(recent[-1]["possession"], 52.5)
        self.assertEqual(recent[-1]["fouls"], 10.0)
        self.assertGreater(
            rows[2]["features"][TEAM_FEATURE_NAMES.index("opponent_elo_20")],
            1500,
        )
        self.assertEqual(
            rows[-1]["features"][TEAM_FEATURE_NAMES.index("matches_5")],
            5,
        )
        self.assertEqual(
            rows[-1]["features"][TEAM_FEATURE_NAMES.index("matches_10")],
            10,
        )
        self.assertEqual(
            rows[-1]["features"][TEAM_FEATURE_NAMES.index("matches_20")],
            20,
        )
        self.assertEqual(
            rows[-1]["features"][TEAM_FEATURE_NAMES.index("venue_matches_20")],
            20,
        )

    def test_recent_goal_stats_split_the_latest_ten_matches_by_venue(self):
        matches = []
        for index in range(1, 12):
            kickoff = f"2023-08-{index:02d}T12:00:00+00:00"
            if index == 1:
                matches.append(_match("old", kickoff, "team", "old-opponent", 9, 0))
            elif index % 2:
                matches.append(_match(f"match-{index}", kickoff, "team", f"opponent-{index}", 2, 1))
            else:
                matches.append(_match(f"match-{index}", kickoff, f"opponent-{index}", "team", 3, 1))

        _, state = build_training_data(matches)
        goal_stats = state["teams"]["team"]["recent_goal_stats"]

        self.assertEqual(goal_stats["home"], {
            "matches": 5,
            "goals_for": 10,
            "goals_against": 5,
            "goals_for_per_match": 2.0,
            "goals_against_per_match": 1.0,
        })
        self.assertEqual(goal_stats["away"], {
            "matches": 5,
            "goals_for": 5,
            "goals_against": 15,
            "goals_for_per_match": 1.0,
            "goals_against_per_match": 3.0,
        })

    def test_training_only_uses_the_selected_espn_season_years(self):
        matches = [
            _match("warmup", "2022-08-01T12:00:00+00:00", "1", "2", 2, 0, 2022),
            _match("training", "2023-08-01T12:00:00+00:00", "1", "2", 1, 0, 2023),
            _match("current", "2026-08-01T12:00:00+00:00", "1", "2", 0, 0, 2026),
        ]

        rows, _ = build_training_data(matches, (2023, 2024, 2025))

        self.assertEqual([row["event_id"] for row in rows], ["training"])
        self.assertEqual(
            rows[0]["features"][TEAM_FEATURE_NAMES.index("goals_for_10")],
            2,
        )

    def test_espn_aliases_with_normalized_name_collisions_use_separate_cache_files(self):
        first = _scoreboard_path("fifa.intercontinental_cup", 2024)
        second = _scoreboard_path("fifa.intercontinental.cup", 2024)

        self.assertNotEqual(first, second)

    def test_poisson_baseline_combines_team_attack_and_defence_with_league_rates(self):
        features = [
            2.0, 1.0, 50.0, 4.0, 12.0, 12.0,
            1.5, 1.2, 50.0, 4.0, 12.0, 12.0,
            1.5, 1.0,
        ]

        home, away = _poisson_baseline(features)
        self.assertAlmostEqual(home, 1.6)
        self.assertAlmostEqual(away, 1.5)

    def test_inference_poisson_baseline_uses_dynamic_feature_offsets(self):
        leaf_tree = {
            "left": [-1],
            "right": [-1],
            "feature": [-2],
            "threshold": [-2.0],
            "value": [2.5],
        }
        model = {
            "version": "espn-hybrid-test",
            "features": ["feature"] * 22,
            "blend_weights": {"home": 0.0, "away": 0.0},
            "global_baseline": {"home": 1.45, "away": 1.15},
            "leagues": {"eng.1": {"home": 1.5, "away": 1.0}},
            "teams": {
                "home": {
                    "home_stats": [2.0, 1.0, 52.0, 5.0, 12.0, 3.0, 10.0, 1.8, 0.9, 1500.0],
                    "matches": 5,
                    "home_matches": 5,
                },
                "away": {
                    "away_stats": [1.5, 0.5, 48.0, 4.0, 10.0, 2.0, 12.0, 1.2, 0.7, 1500.0],
                    "matches": 5,
                    "away_matches": 5,
                },
            },
            "forests": {"home": [leaf_tree], "away": [leaf_tree]},
        }
        fixture = {
            "home_team_id": "home",
            "away_team_id": "away",
            "league_id": "eng.1",
            "match_date": "2026-12-22",
            "match_time": "18:30",
        }

        result = analyze_espn_fixture(fixture, model)

        self.assertAlmostEqual(result["expected_home_goals"], 2.0 * 0.5 / 1.5, places=2)
        self.assertAlmostEqual(result["expected_away_goals"], 1.5 * 1.0 / 1.0, places=2)

    def test_local_inference_uses_opponent_adjusted_context_features(self):
        context_index = FEATURE_NAMES.index("home_attack_minus_away_defense_10")
        home_features = [0.0] * len(TEAM_FEATURE_NAMES)
        away_features = [0.0] * len(TEAM_FEATURE_NAMES)
        for features, values in (
            (home_features, {
                "goals_for_10": 3,
                "goals_against_10": 0.5,
                "elo_rating": 1600,
                "schedule_opponent_elo_5": 1520,
            }),
            (away_features, {
                "goals_for_10": 1,
                "goals_against_10": 1.5,
                "elo_rating": 1400,
                "schedule_opponent_elo_5": 1480,
            }),
        ):
            for name, value in values.items():
                features[TEAM_FEATURE_NAMES.index(name)] = value

        model = {
            "version": "espn-hybrid-context-test",
            "features": list(FEATURE_NAMES),
            "team_feature_names": list(TEAM_FEATURE_NAMES),
            "match_context_feature_names": list(MATCH_CONTEXT_FEATURE_NAMES),
            "team_feature_count": len(TEAM_FEATURE_NAMES),
            "team_window": TEAM_WINDOW,
            "team_history_window": TEAM_HISTORY_WINDOW,
            "blend_weights": {"home": 1, "away": 1},
            "global_baseline": {"home": 1.45, "away": 1.15},
            "leagues": {"eng.1": {"home": 1.5, "away": 1.0}},
            "teams": {
                "home": {
                    "home_stats": home_features,
                    "matches": 20,
                    "home_matches": 10,
                },
                "away": {
                    "away_stats": away_features,
                    "matches": 20,
                    "away_matches": 10,
                },
            },
            "forests": {
                "home": [{
                    "left": [1, -1, -1],
                    "right": [2, -1, -1],
                    "feature": [context_index, -2, -2],
                    "threshold": [0, -2, -2],
                    "value": [0, 0.5, 3],
                }],
                "away": [{
                    "left": [-1],
                    "right": [-1],
                    "feature": [-2],
                    "threshold": [-2],
                    "value": [1],
                }],
            },
        }

        result = analyze_espn_fixture({
            "home_team_id": "home",
            "away_team_id": "away",
            "league_id": "eng.1",
            "match_date": "2026-12-29",
            "match_time": "18:30",
        }, model)

        self.assertEqual(result["expected_home_goals"], 3)

    def test_blend_weights_are_calibrated_on_market_probabilities(self):
        targets = np.asarray([[0, 0], [1, 0], [0, 1], [2, 1], [1, 1], [3, 0]])
        ml_predictions = np.asarray([
            [0.7, 0.4], [1.4, 0.6], [0.6, 1.3],
            [1.8, 0.9], [1.1, 1.1], [2.4, 0.5],
        ])
        poisson_predictions = np.asarray([[1.2, 1.0]] * len(targets))
        sample_weights = np.ones(len(targets))

        blend_weights = _select_blend_weights(
            targets,
            ml_predictions,
            poisson_predictions,
            sample_weights,
        )
        blended = np.column_stack((
            blend_weights["home"] * ml_predictions[:, 0]
            + (1 - blend_weights["home"]) * poisson_predictions[:, 0],
            blend_weights["away"] * ml_predictions[:, 1]
            + (1 - blend_weights["away"]) * poisson_predictions[:, 1],
        ))

        self.assertTrue(all(0.1 <= weight <= 0.9 for weight in blend_weights.values()))
        self.assertGreaterEqual(_market_brier_score(targets, blended, sample_weights), 0)
        self.assertLessEqual(_market_brier_score(targets, blended, sample_weights), 1)

    def test_python_inference_returns_modelled_goal_and_market_probabilities(self):
        leaf_tree = {
            "left": [-1],
            "right": [-1],
            "feature": [-2],
            "threshold": [-2.0],
            "value": [1.5],
        }
        model = {
            "version": "espn-hybrid-test",
            "team_window": 10,
            "blend_weights": {"home": 0.65, "away": 0.65},
            "global_baseline": {"home": 1.45, "away": 1.15},
            "leagues": {"eng.1": {"home": 1.5, "away": 1.1}},
            "teams": {
                "101": {
                    "stats": [1.8, 1.0, 52.0, 5.0, 12.0, 10.0],
                    "matches": 5,
                    "recent_goal_stats": {
                        "home": {
                            "matches": 3,
                            "goals_for": 5,
                            "goals_against": 2,
                            "goals_for_per_match": 1.67,
                            "goals_against_per_match": 0.67,
                        },
                        "away": {
                            "matches": 2,
                            "goals_for": 1,
                            "goals_against": 3,
                            "goals_for_per_match": 0.5,
                            "goals_against_per_match": 1.5,
                        },
                    },
                },
                "202": {"stats": [1.2, 1.4, 48.0, 4.0, 11.0, 13.0], "matches": 5},
            },
            "forests": {"home": [leaf_tree], "away": [leaf_tree]},
        }
        fixture = {
            "home_team_id": "101",
            "away_team_id": "202",
            "league_id": "eng.1",
            "match_date": "2026-12-22",
            "match_time": "18:30",
        }

        result = analyze_espn_fixture(fixture, model)
        model_without_display_stats = {
            **model,
            "teams": {
                team_id: {
                    key: value
                    for key, value in team.items()
                    if key != "recent_goal_stats"
                }
                for team_id, team in model["teams"].items()
            },
        }
        baseline = analyze_espn_fixture(fixture, model_without_display_stats)

        self.assertEqual(result["analysis_status"], "ESPN_HYBRID_ML_POISSON")
        self.assertEqual(result["model_version"], "espn-hybrid-test")
        self.assertEqual(result["recent_goal_stats"]["window"], 10)
        self.assertEqual(result["recent_goal_stats"]["scope"], "all_competitions")
        self.assertEqual(
            result["recent_goal_stats"]["home_team"],
            model["teams"]["101"]["recent_goal_stats"],
        )
        self.assertEqual(result["expected_home_goals"], baseline["expected_home_goals"])
        self.assertEqual(result["expected_away_goals"], baseline["expected_away_goals"])
        self.assertEqual(result["prob_over_2_5"], baseline["prob_over_2_5"])
        self.assertEqual(result["prob_under_2_5"], baseline["prob_under_2_5"])
        self.assertEqual(result["prob_btts"], baseline["prob_btts"])
        self.assertGreater(result["expected_home_goals"], 0)
        self.assertGreater(result["expected_away_goals"], 0)
        self.assertAlmostEqual(
            result["prob_home_win"] + result["prob_draw"] + result["prob_away_win"],
            1.0,
            places=2,
        )
        self.assertFalse(result["data_coverage"]["used_fallback"])
        expected_window = 10 if len(model.get("features", [])) > 14 else 5
        self.assertEqual(
            result["data_coverage"]["home_team"]["window"],
            expected_window,
        )

    def test_inference_reports_league_fallback_for_teams_without_recent_matches(self):
        model = {
            "version": "espn-hybrid-test",
            "features": ["feature"] * 22,
            "blend_weights": {"home": 0.65, "away": 0.65},
            "global_baseline": {"home": 1.45, "away": 1.15},
            "leagues": {"eng.1": {"home": 1.5, "away": 1.1}},
            "teams": {"partial-home": {"matches": 3}},
            "forests": {
                "home": [{
                    "left": [-1], "right": [-1], "feature": [-2],
                    "threshold": [-2.0], "value": [1.5],
                }],
                "away": [{
                    "left": [-1], "right": [-1], "feature": [-2],
                    "threshold": [-2.0], "value": [1.2],
                }],
            },
        }
        fixture = {
            "home_team_id": "partial-home",
            "away_team_id": "missing-away",
            "league_id": "eng.1",
            "match_date": "2026-12-22",
            "match_time": "18:30",
        }

        result = analyze_espn_fixture(fixture, model)

        self.assertTrue(result["data_coverage"]["used_fallback"])
        self.assertEqual(result["data_coverage"]["home_team"]["window"], 10)
        self.assertEqual(result["data_coverage"]["home_team"]["recent_matches"], 3)
        self.assertTrue(result["data_coverage"]["home_team"]["used_fallback"])
        self.assertEqual(result["data_coverage"]["away_team"]["recent_matches"], 0)


if __name__ == "__main__":
    unittest.main()
