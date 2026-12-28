import unittest

import numpy as np
import pandas as pd

from minutes import BASE, TECH, indicators, signals


class SnapshotTest(unittest.TestCase):
    def test_future(self):
        dates = pd.bdate_range("2025-01-01", periods=8).strftime("%Y-%m-%d")
        daily = pd.DataFrame(
            {"preclose": 100, "turn": 3, "volume": 1600, "isST": 0, "tradestatus": 1},
            index=dates,
        )
        clock = [
            "09:45",
            "10:00",
            "10:15",
            "10:30",
            "10:45",
            "11:00",
            "11:15",
            "11:30",
            "13:15",
        ]
        b = pd.DataFrame(
            {
                "date": dates.repeat(len(clock)),
                "clock": clock * 8,
                "volume": 100,
                "amount": 10400,
                "high": 106,
                "low": 100,
                "close": 105,
            }
        )
        before = signals(b, daily).iloc[-1]
        b.loc[b.index[-1], ["volume", "amount", "close", "high"]] = [
            10000,
            1100000,
            110,
            110,
        ]
        daily.loc[dates[-1], ["turn", "volume"]] = [50, 50000]
        after = signals(b, daily).iloc[-1]
        pd.testing.assert_series_equal(before[BASE + TECH], after[BASE + TECH])
        self.assertAlmostEqual(after.vwap_gap, 105 / 104 - 1)
        self.assertAlmostEqual(after["turn"], 1.5)
        self.assertTrue(np.isfinite(indicators(b).iloc[-1]).all())
