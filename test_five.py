import unittest

import pandas as pd

from evaluate_compare import choose
from five_features import aggregate
from five_test import select, summary


class FrozenTests(unittest.TestCase):
    def test_candle_labels(self):
        bars = pd.DataFrame(
            {
                "ts": pd.to_datetime(
                    [
                        "2022-01-04 " + x
                        for x in ["09:35", "09:40", "09:45", "09:50", "11:30", "13:05"]
                    ]
                ),
                "open": [1, 2, 3, 4, 5, 6],
                "high": [3, 4, 5, 6, 7, 8],
                "low": [1, 2, 3, 4, 5, 6],
                "close": [2, 3, 4, 5, 6, 7],
                "volume": 5,
                "amount": 12,
            }
        )
        a = aggregate(bars)
        self.assertEqual(
            a.ts.dt.strftime("%H:%M").tolist(), ["09:45", "10:00", "11:30", "13:15"]
        )
        self.assertEqual(a.iloc[0, 1:].tolist(), [1, 5, 1, 4, 15, 36])

    def test_order_parity(self):
        p = pd.DataFrame(
            {
                "date": ["a"] * 7,
                "clock": ["09:45"] * 6 + ["10:00"],
                "code": list("abcdefg"),
                "V0": [0.6, 0.7, 0.8, 0.9, 0.5, 0.4, 1],
                "TwoStage": [0.01, -1, 0.02, 0.03, 0.05, 0.1, 0.2],
            }
        )
        for rule in ["V0", "TwoStage", "Hybrid"]:
            pd.testing.assert_frame_equal(choose(p, rule, False), select(p, rule))

    def test_cash(self):
        q = pd.DataFrame(
            {
                "date": ["a", "a"],
                "entry": [1, None],
                "y": [0.05, None],
                "op": [1.0515, None],
                "locked": False,
                "action": False,
                "sealed": 1,
            }
        )
        s, r = summary(q, ["a", "b"])
        self.assertEqual(s.tolist(), [0.01, 0])
        self.assertEqual(r["fills"], 1)
