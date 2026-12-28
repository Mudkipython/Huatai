import unittest

import pandas as pd

from board_eval import DATES, execute
from board_roll import CAL


class TestBoard(unittest.TestCase):
    def test_folds(self):
        folds = pd.read_csv(
            "research/board_folds.csv",
            parse_dates=["start_train", "last_exit", "start_test", "end_test"],
        )
        self.assertEqual(len(folds), 216)
        for f in folds.itertuples():
            self.assertLess(f.last_exit, f.start_test)
            self.assertGreaterEqual(
                f.start_train, CAL[CAL.get_loc(f.start_test) - f.window - 1]
            )
        for _, g in folds.groupby(["minute", "window"]):
            self.assertEqual(
                [
                    day
                    for f in g.itertuples()
                    for day in CAL[(CAL >= f.start_test) & (CAL <= f.end_test)]
                ],
                list(DATES[:-1]),
            )

    def test_delay_blocks_reentry(self):
        d = pd.DataFrame(
            {
                "code": ["A"] * 4,
                "dt": DATES[:4],
                "op": [10, 9, 8.1, 9],
                "prev": [10, 10, 9, 8.1],
                "volume": 10,
                "factor": 1,
            }
        ).set_index("code")
        orders = pd.DataFrame(
            {
                "code": ["A", "A"],
                "dt": DATES[:2],
                "next_day": DATES[1:3],
                "entry": 10,
                "exit_px": 9,
                "is_locked": True,
                "factor": 1,
                "seal": 0,
            }
        )
        result = execute(orders, d)
        self.assertEqual(len(result), 1)
        self.assertEqual(result.exit_day.iloc[0], DATES[3])
        self.assertAlmostEqual(result.gross.iloc[0], -0.1)
