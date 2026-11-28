"""Read only public-facing cohort aggregates from the local benchmark output."""
import json
import math
import os
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / 'sirius/data/benchmark.json'
VALUES = ('precision_at_3_pct', 'fill_rate_pct', 'variant_share_pct')
KEYS = {(c,s,m) for c in ('A','B') for s in ('all','B2B','B2C')
        for m in ('popularity','copurchase','sirius')}


def report(path=None):
    src = Path(path or os.environ.get('SIRIUS_BENCHMARK', DEFAULT))
    data = json.loads(src.read_text(encoding='utf-8'))
    metrics = []
    for row in data['metrics']:
        entry = {k: row[k] for k in ('cohort','segment','method','clients',*VALUES)}
        if type(entry['clients']) is not int or entry['clients'] < 0:
            raise ValueError('Invalid client count')
        for k in VALUES:
            value = entry[k]
            if value is not None and (type(value) not in (float,int) or not math.isfinite(value) or not 0 <= value <= 100):
                raise ValueError('Invalid aggregate')
        metrics.append(entry)
    if len(metrics) != len(KEYS) or {(r['cohort'], r['segment'], r['method']) for r in metrics} != KEYS:
        raise ValueError('Incomplete benchmark report')
    return {'metrics':metrics}
