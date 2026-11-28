"""Read only public-facing cohort aggregates from the local benchmark output."""
import json
import math
import os
from datetime import datetime
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / 'sirius/data/benchmark.json'
VALUES = ('precision_at_3_pct', 'fill_rate_pct', 'variant_share_pct')
KEYS = {(c,s,m) for c in ('A','B') for s in ('all','B2B','B2C')
        for m in ('popularity','copurchase','sirius')}
AUDIT_COUNTS = ('clients', 'filled_before', 'filled_after', 'hits_before', 'hits_after')


def storefront_audit(value):
    """Allowlist the measured B2B sample and omit incomplete optional data."""
    if not isinstance(value, dict) or value.get('cohort') != 'B_B2B_empty_copurchase':
        return None
    timestamp = value.get('measured_at')
    if not isinstance(timestamp, str):
        return None
    try:
        measured_at = datetime.fromisoformat(timestamp)
    except ValueError:
        return None
    if measured_at.utcoffset() is None:
        return None
    counts = {key: value.get(key) for key in AUDIT_COUNTS}
    if any(type(count) is not int for count in counts.values()):
        return None
    clients, before, after, hits_before, hits_after = counts.values()
    if not (0 <= before <= after <= clients and clients > 0
            and 0 <= hits_before <= 3 * before and hits_before <= hits_after <= 3 * after):
        return None
    precision = 'milliseconds' if measured_at.microsecond else 'seconds'
    return {'cohort': 'B_B2B_empty_copurchase', 'measured_at': measured_at.isoformat(timespec=precision), **counts}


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
    result = {'metrics':metrics}
    audit = storefront_audit(data.get('storefront_audit'))
    if audit is not None:
        result['storefront_audit'] = audit
    return result
