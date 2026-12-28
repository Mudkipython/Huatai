import unittest

import numpy as np
import pandas as pd

from compare import regime
from evaluate_compare import choose
from factors import history


class CompareTests(unittest.TestCase):
    def test_history_cut(self):
        d = pd.DataFrame(
            {
                "hit": [True, True, False],
                "sealed": [True, False, False],
                "open": [10, 11, 12],
                "prev": [10, 10, 10],
            }
        )
        base = history(d)
        self.assertEqual(base.n_hit.tolist(), [0, 1, 2])
        self.assertAlmostEqual(base.hit_gap.iloc[1], 0.1)
        d.loc[1, "sealed"] = True
        d.loc[2, "open"] = 100
        pd.testing.assert_frame_equal(base.iloc[:2], history(d).iloc[:2])

    def test_concurrent(self):
        p = pd.DataFrame(
            {
                "date": "a",
                "clock": ["09:45", "09:45", "10:00"],
                "code": ["a", "b", "c"],
                "V0": [0.6, 0.8, 0.99],
                "TwoStage": [0.01, -0.01, 0.02],
            }
        )
        self.assertEqual(choose(p, "V0", True).code.tolist(), ["b"])
        self.assertEqual(choose(p, "Hybrid", False).code.tolist(), ["a", "c"])

    def test_state_before_close(self):
        rng = np.random.default_rng(42)
        m = pd.DataFrame(
            {
                "date": range(64),
                "market": rng.normal(size=64),
                "dispersion": rng.random(64),
            }
        )
        orig = regime(m, 60)
        m.loc[61:, "market"] = 20
        self.assertEqual(orig[61], regime(m, 60)[61])
