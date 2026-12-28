import unittest
from datetime import datetime
from paper.practice import active, eligible
from paper.scan import TZ


class Practice(unittest.TestCase):
    def test_window(self):
        for t, expected in [('09:49', False), ('09:50', True), ('11:30', False),
                            ('13:00', True), ('14:55', False)]:
            self.assertEqual(active(datetime.fromisoformat('2026-12-28 '+t)), expected)

    def test_open_limit(self):
        dt = datetime(2026, 12, 28, 14, 20, tzinfo=TZ)
        q = dict(at='20261228142000', name='测试', last=10.5, prev=10, high=11, cap=11)
        self.assertTrue(eligible('sh600000', q, dt))
        for change in [dict(last=11),dict(last=10.49),dict(name='*ST测试'),dict(at='20261228141000')]:
            self.assertFalse(eligible('sh600000', q | change, dt))
