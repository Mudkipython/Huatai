import unittest
from datetime import datetime
from paper.practice import active, eligible
from paper.scan import TZ


class Practice(unittest.TestCase):
    def test_window(self):
        for t, expected in [('09:31', True), ('09:45', False), ('09:49', False), ('09:50', True), ('11:30', False),
                            ('13:00', True), ('14:55', False)]:
            self.assertEqual(active(datetime.fromisoformat('2026-12-28 '+t)), expected)

    def test_open_limit(self):
        dt = datetime(2026, 12, 28, 14, 20, tzinfo=TZ)
        q = dict(at='20261228142000', name='测试', last=10.5, prev=10, high=11, cap=11)
        self.assertTrue(eligible('sh600000', q, dt))
        for change in [dict(last=11),dict(last=10.49),dict(name='*ST测试'),dict(at='20261228141000')]:
            self.assertFalse(eligible('sh600000', q | change, dt))

    def test_multi(self):
        from unittest.mock import patch
        from paper.practice import shortlist
        dt = datetime(2026,12,28,14,20,tzinfo=TZ)
        codes = ['sh'+str(600000+i) for i in range(14)]
        data = {c:dict(at='20261228142000',name='例',last=10.5+i*.01,
                       prev=10,high=11,cap=11) for i,c in enumerate(codes)}
        data[codes[-1]]['last']=11
        with patch('paper.practice.quotes',return_value=data), patch('paper.practice.now',return_value=dt) as clock:
            r = shortlist({}, codes)
            self.assertEqual(len(r['picks']),10)
            self.assertEqual(r['pick']['code'],'600012')
            self.assertNotIn('score',r['pick'])
            clock.return_value=dt.replace(hour=9,minute=46)
            for q in data.values():
                q['at']='20261228094600'
            m=shortlist({},codes[:2],{codes[0]:.71,codes[1]:.53})
            self.assertEqual([x['score'] for x in m['picks']],[.71,.53])

    def test_board(self):
        dt = datetime(2026,12,28,14,20,tzinfo=TZ)
        q = dict(at='20261228142000',name='测试',last=10.5,prev=10,high=10.7,cap=11)
        for code in ['sh688001','sz300001','bj920001']:
            self.assertFalse(eligible(code,q,dt))
        self.assertTrue(eligible('sz003006',q,dt))
