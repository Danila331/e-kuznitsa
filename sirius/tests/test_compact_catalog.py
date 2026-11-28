"""Deterministic sparse delays and canonical phrase lookup on synthetic inputs."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import catalog
from benchmark.lag_histogram import BINS, LagHistogram


class CompactCatalogTests(unittest.TestCase):
    def test_legacy_and_indexed_use_first_seen_phrase_variant_on_ties(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'catalog.sqlite3'
            with closing(sqlite3.connect(path)) as db, db:
                db.execute('create table offer(name text, url text)')
                db.executemany('insert into offer values (?,?)', [
                    ('Atlas Reader', 'https://store.example/alpha/1'),
                    ('ATLAS Reader', 'https://store.example/beta/2'),
                ])
            try:
                with patch.object(catalog, 'DB', path):
                    catalog.lexicon.cache_clear()
                    legacy = catalog.lexicon()
                    self.assertEqual(legacy[('atlas', 'reader')], ('Atlas Reader', 'alpha'))
                    with closing(sqlite3.connect(path)) as db, db:
                        self.assertEqual(catalog.install_lexicon(db), len(legacy))
                    catalog.lexicon.cache_clear()
                    self.assertEqual(catalog.lexicon(), legacy)
            finally:
                catalog.lexicon.cache_clear()

    def test_sparse_age_ranges_match_the_unsliced_legacy_array(self):
        n = 3
        source, target = 1, 2
        cells = np.zeros((BINS,n,n), dtype=np.uint8)
        cells[[0,2,27],source,target] = [1,4,3]
        entries = {((source*BINS+bin_index)*n+target): int(cells[bin_index,source,target])
                   for bin_index in (0,2,27)}
        hist = LagHistogram.from_events(n, entries)
        migrated = LagHistogram.from_legacy(cells,n)
        dense = cells.astype(np.float32)
        for lo in range(BINS):
            for hi in range(lo,BINS):
                expected = dense[lo:hi+1,source].sum(axis=0)
                np.testing.assert_array_equal(hist.sum_range(source,lo,hi), expected)
                np.testing.assert_array_equal(migrated.sum_range(source,lo,hi), expected)

    def test_prepare_cannot_replace_its_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            workbook, feed = root/'organizer.xlsx', root/'public.yml.gz'
            workbook.write_bytes(b'workbook example')
            feed.write_bytes(b'feed example')
            alias = root/'hardlink.sqlite3'
            os.link(workbook, alias)
            for output in (workbook, feed, alias):
                result = subprocess.run([sys.executable,'-B',str(ROOT/'tools/prepare.py'),
                                         str(workbook),str(feed),'--output',str(output)],
                                        text=True,capture_output=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn('--output must differ', result.stderr)
            self.assertEqual(workbook.read_bytes(), b'workbook example')
            self.assertEqual(feed.read_bytes(), b'feed example')


if __name__ == '__main__':
    unittest.main()
