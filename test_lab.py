import unittest
from lab import demo, parse, evaluate


class Lab(unittest.TestCase):
    def test_filter(self):
        sample = dict(next(demo()), st=0, last=1050, high=1100)
        for change, expected in [({}, 1), ({'main':0}, 0), ({'st':1}, 0),
                                 ({'last':1049}, 0), ({'last':1100}, 0)]:
            picks, _ = evaluate(parse([sample | change]), 15)
            self.assertEqual(len(picks), expected)
            if picks:
                self.assertEqual(picks[0]['touched'], 1)
                self.assertEqual(picks[0]['model_rank'], '')

    def test_duplicate(self):
        row = next(demo())
        with self.assertRaises(ValueError):
            parse([row, row])

    def test_future_labels(self):
        rows = list(demo())[:22*30]
        before, daily = evaluate(parse(rows), 15)
        self.assertEqual(len(daily), 1)
        for row in rows[-60:]:
            row['exit'] *= 2
        after, changed = evaluate(parse(rows), 15)
        self.assertEqual(before, after)
        self.assertNotEqual(daily, changed)
        _, free = evaluate(parse(rows), 0)
        self.assertAlmostEqual(free[0]['gbdt'] - changed[0]['gbdt'], .0015)
