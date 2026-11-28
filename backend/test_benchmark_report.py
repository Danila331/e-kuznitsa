import json
from pathlib import Path
import tempfile
import unittest

from benchmark_report import report
from server import allowed_request, configured_origin


class BenchmarkReportTest(unittest.TestCase):
    def test_configured_studio_origin(self):
        origin = configured_origin('https://studio.example/')
        self.assertTrue(allowed_request('127.0.0.1:8772', origin, origin))
        self.assertTrue(allowed_request('studio.example', origin, origin))
        self.assertFalse(allowed_request('studio.example', 'https://elsewhere.example', origin))
        self.assertFalse(allowed_request('elsewhere.example', origin, origin))
        self.assertFalse(allowed_request('studio.example', origin, None))
        self.assertTrue(allowed_request('127.0.0.1:8772', None, None))
        for bad in ('http://studio.example', 'https://*.example', 'https://studio.example/path'):
            with self.assertRaises(ValueError):
                configured_origin(bad)

    def test_cohort_fields_only(self):
        rows = [dict(cohort=c,segment=s,method=m,clients=2,precision_at_3_pct=33.3,
                     fill_rate_pct=100.0,variant_share_pct=None,private_marker='not for display')
                for c in ('A','B') for s in ('all','B2B','B2C')
                for m in ('popularity','copurchase','sirius')]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'benchmark.json'
            path.write_text(json.dumps({'metrics':rows,'unrelated':'not for display'}))
            answer=report(path)
            self.assertEqual(len(answer['metrics']),18)
            self.assertNotIn('not for display',json.dumps(answer))
            self.assertNotIn('storefront_audit', answer)
            audit = {'cohort': 'B_B2B_empty_copurchase', 'measured_at': '2026-11-28T04:20:03.241+00:00',
                     'clients': 4, 'filled_before': 2, 'filled_after': 3, 'hits_before': 1, 'hits_after': 1}
            path.write_text(json.dumps({'metrics':rows,'storefront_audit':{**audit,'private_marker':'not for display'}}))
            self.assertEqual(report(path)['storefront_audit'], audit)
            for optional in (None, {}, {'clients': 0}, {**audit, 'clients': True}, {**audit, 'filled_after': 5},
                             {**audit, 'hits_before': 10}, {**audit, 'measured_at': 'invalid'},
                             {**audit, 'measured_at': '2026-11-28T04:20:03'}, {**audit, 'cohort': 'other'}):
                with self.subTest(optional=optional):
                    path.write_text(json.dumps({'metrics':rows,'storefront_audit':optional}))
                    self.assertNotIn('storefront_audit', report(path))
            rows[-1]['method']='popularity'
            path.write_text(json.dumps({'metrics':rows}))
            with self.assertRaises(ValueError):
                report(path)


if __name__=='__main__':unittest.main()
