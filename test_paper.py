import unittest
from datetime import datetime

from paper.scan import TZ, first, fresh


class Paper(unittest.TestCase):
    def test_cut(self):
        b = [
            {
                "day": f"2026-01-{1 + i // 10:02} {10 + i % 10:02}:00:00",
                "open": 10,
                "high": 10,
                "low": 10,
                "close": 10,
                "volume": 10,
                "amount": 100,
            }
            for i in range(120)
        ]
        q = {"prev": 10, "cap": 11}
        day = "2026-12-28"
        b.append(
            {
                "day": day + " 09:45:00",
                "open": 10,
                "high": 10.9,
                "low": 10,
                "close": 10.7,
                "amount": 107,
                "volume": 10,
            }
        )
        a = first(b, day, q)
        self.assertEqual(len(a), 22)
        self.assertEqual(a, first(b + [{"day": day + " 10:00:00"}], day, q))
        b[-1]["high"] = 11
        self.assertIsNone(first(b, day, q))

    def test_fresh(self):
        now = datetime(2026, 12, 28, 9, 46, tzinfo=TZ)
        self.assertTrue(fresh({"at": "20261228094550", "prev": 10, "last": 11}, now))
        self.assertFalse(fresh({"at": "20261225094550", "prev": 10, "last": 11}, now))
