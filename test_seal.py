import unittest

import numpy as np
import pandas as pd

from seal import execution
from seal_models import orders


class SealTest(unittest.TestCase):
    def test_entry(self):
        hit = {"low": 9, "volume": 100, "open": 9}
        pinned = {"low": 10, "volume": 200, "open": 10}
        self.assertTrue(np.isnan(execution([hit, pinned], 0, 10, True)))
        self.assertEqual(execution([hit, pinned, hit], 0, 10, True), 10)
        self.assertTrue(np.isnan(execution([hit, pinned, hit], 0, 10, False)))
        self.assertEqual(execution([hit, hit], 0, 10, False), 9)

    def test_no_backfill(self):
        t = pd.DataFrame(
            {
                "date": "a",
                "clock": ["09:45"] * 5 + ["11:30"],
                "code": range(6),
                "ensemble": [0.5] * 5 + [0.99],
                "entry": [np.nan] * 5 + [1],
            }
        )
        self.assertEqual(orders(t, "ensemble").code.tolist(), list(range(5)))
