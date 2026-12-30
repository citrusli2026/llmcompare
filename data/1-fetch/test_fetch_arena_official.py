import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
import fetch_arena_leaderboards as arena


class TestOfficialArena(unittest.TestCase):
    def rows(self, count=120, stale=False):
        day = (datetime.now(timezone.utc).date() - timedelta(days=10 if stale else 0)).isoformat()
        return [{"row_idx": i * 3, "row": {"model_name": f"m{i}", "organization": "vendor", "rating": 1400-i, "rank": i+1, "vote_count": 100.0, "category": "overall", "leaderboard_publish_date": day}} for i in range(count)]

    def fetch(self, rows):
        def response(url, **kwargs):
            params = parse_qs(urlparse(url).query)
            self.assertEqual(params["where"], ['"category"=\'overall\''])
            offset = int(params["offset"][0])
            return {"num_rows_total": len(rows), "rows": rows[offset:offset+100]}
        return response

    def test_pagination_and_category(self):
        with patch.object(arena, "fetch_json", side_effect=self.fetch(self.rows())) as fetch:
            day, entries = arena.fetch_official_board("text_style_control")
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(len(entries), 120)
        self.assertEqual(entries[0], {"model": "m0", "vendor": "vendor", "rank": 1, "score": 1400, "votes": 100})

    def test_stale_rejected(self):
        with patch.object(arena, "fetch_json", side_effect=self.fetch(self.rows(stale=True))):
            self.assertIsNone(arena.fetch_official_board("webdev"))

    def test_incomplete_rejected(self):
        with patch.object(arena, "fetch_json", side_effect=[{"num_rows_total": 120, "rows": self.rows()[:100]}, None]):
            self.assertIsNone(arena.fetch_official_board("vision_style_control"))

    def test_duplicate_and_non_overall_rejected(self):
        rows = self.rows()
        rows[100]["row_idx"] = rows[0]["row_idx"]
        with patch.object(arena, "fetch_json", side_effect=self.fetch(rows)):
            self.assertIsNone(arena.fetch_official_board("webdev"))
        rows = self.rows()
        rows[0]["row"]["category"] = "coding"
        with patch.object(arena, "fetch_json", side_effect=self.fetch(rows)):
            self.assertIsNone(arena.fetch_official_board("webdev"))

    def test_null_and_integer_float_votes(self):
        rows = self.rows()
        rows[0]["row"]["vote_count"] = None
        with patch.object(arena, "fetch_json", side_effect=self.fetch(rows)):
            _, entries = arena.fetch_official_board("text_style_control")
        self.assertIsNone(entries[0]["votes"])
        self.assertIsInstance(entries[1]["votes"], int)
