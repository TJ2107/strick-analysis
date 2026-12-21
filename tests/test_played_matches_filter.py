import unittest
from datetime import datetime

from modules.played_matches_filter import PlayedMatchesFilter


class PlayedMatchesFilterTests(unittest.TestCase):
    def setUp(self):
        self.match_filter = PlayedMatchesFilter()
        self.match_filter.current_time = datetime(2026, 12, 21, 12, 0)

    def test_keeps_only_matches_that_have_not_started(self):
        matches = [
            {"home_team": "Past", "match_date": "2026-12-20", "match_time": "18:00"},
            {"home_team": "Started", "match_date": "2026-12-21", "match_time": "11:00"},
            {"home_team": "Soon", "match_date": "2026-12-21", "match_time": "12:10"},
            {"home_team": "Upcoming today", "match_date": "2026-12-21", "match_time": "12:30"},
            {"home_team": "Upcoming later", "match_date": "2026-12-22", "match_time": "TBD"},
            {"home_team": "Finished", "match_date": "2026-12-22", "match_time": "18:00", "status": "FINISHED"},
            {"home_team": "Live", "match_date": "2026-12-22", "match_time": "18:00", "status": "IN_PROGRESS"},
            {"home_team": "Unknown date", "match_date": "TBD", "match_time": "18:00"},
            {"home_team": "Invalid date", "match_date": "not-a-date", "match_time": "18:00"},
        ]

        filtered = self.match_filter.filter_out_played_matches(matches)

        self.assertEqual(
            [match["home_team"] for match in filtered],
            ["Upcoming today", "Upcoming later"],
        )


if __name__ == "__main__":
    unittest.main()
