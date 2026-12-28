import unittest

import pandas as pd

from paper.accounts import initial, trade
from paper.six import TIMES
from six_train import CAL


class SixTests(unittest.TestCase):
    def setUp(self):
        self.accounts = initial()
        self.a = self.accounts["S1_full"]
        self.day = "2026-12-28"
        self.a["orders"].append(
            {
                "day": self.day,
                "status": "pending",
                "code": "600000",
                "quote": "20261228100000",
            }
        )
        self.q = {
            "name": "示例",
            "ask": 10,
            "cap": 11,
            "bid": 10.5,
            "floor": 9,
            "asklots": 20,
            "bidlots": 20,
            "at": "20261228100500",
        }

    def test_lifecycle(self):
        for _ in range(2):
            trade(self.a, self.q, self.day, "buy")
        self.assertEqual(self.a["cash"], 79970)
        self.assertEqual(self.accounts["S1_rule"]["cash"], 100000)
        trade(self.a, self.q, self.day, "sell")
        self.assertTrue(self.a["position"])
        tomorrow = "2026-12-29"
        trade(self.a, self.q | {"bid": 9}, tomorrow, "sell")
        self.assertTrue(self.a["position"])
        for _ in range(2):
            trade(self.a, self.q | {"at": "20261229093530"}, tomorrow, "sell")
        self.assertEqual(self.a["cash"], 100970)
        self.assertIsNone(self.a["position"])

    def test_limit(self):
        trade(self.a, self.q | {"ask": 11}, self.day, "buy")
        self.assertEqual(self.a["orders"][0]["status"], "unfilled")

    def test_splits(self):
        a = pd.read_csv("research/six_folds.csv")
        self.assertEqual(len(a), 96)
        self.assertTrue((a.label_end < a.test_start).all())
        for _, g in a.groupby(["method", "w", "t"]):
            self.assertEqual(
                [
                    d
                    for r in g.itertuples()
                    for d in CAL[(CAL >= r.test_start) & (CAL <= r.test_end)]
                ],
                list(CAL[505:-1]),
            )
        results = pd.read_csv("research/six_metrics.csv")
        self.assertEqual(len(results), 30)
        self.assertEqual(set(results.strategy), set(TIMES))
