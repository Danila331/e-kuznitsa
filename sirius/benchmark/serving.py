"""Portable aggregates required by Ranker. No account, transaction, or event rows."""
import json
from typing import BinaryIO

import numpy as np

if __package__:
    from .lag_histogram import LagHistogram
    from .ranker import Ranker, week
else:
    from lag_histogram import LagHistogram
    from ranker import Ranker, week

VERSION = 2
COUNT_ARRAYS = ("co", "seq", "adj", "grpseq")
VALUE_ARRAYS = ("g", "latest", "cos", "ease", "time_stages", "is_renew", "text", "cross")


class ServingSnapshot(Ranker):
    def __init__(self, source: BinaryIO):
        with np.load(source, allow_pickle=False) as stored:
            version = stored["version"].item()
            if version not in (1, VERSION):
                raise ValueError("Неизвестная версия агрегатов Sirius.")
            self.cutoff = stored["cutoff"].item()
            self.w = week(self.cutoff)
            self.ids = stored["ids"].tolist()
            self.idx = {sku: i for i, sku in enumerate(self.ids)}
            self.n = len(self.ids)
            for key in VALUE_ARRAYS:
                setattr(self, key, stored[key])
            for key in COUNT_ARRAYS:
                setattr(self, key, stored[key].astype(np.float64))
            if version == 1:
                self.lag_histogram = LagHistogram.from_legacy(stored["delays"], self.n)
            else:
                self.lag_histogram = LagHistogram(self.n, stored["lag_indptr"],
                                                  stored["lag_targets"], stored["lag_counts"])
            keys = json.loads(stored["pop_keys"].item())
            self.pops = {tuple(key) if isinstance(key, list) else key: values
                         for key, values in zip(keys, stored["pop_values"])}
            self.pop = self.pops["all"]


def save_serving_snapshot(snapshot, destination: BinaryIO):
    arrays = {key: getattr(snapshot, key) for key in VALUE_ARRAYS}
    for key in COUNT_ARRAYS:
        counts = getattr(snapshot, key)
        dtype = np.min_scalar_type(int(counts.max()))
        arrays[key] = counts.astype(dtype)
    lag = snapshot.lag_histogram
    keys = sorted(snapshot.pops, key=repr)
    np.savez_compressed(destination, version=VERSION, cutoff=snapshot.cutoff,
                        ids=snapshot.ids, pop_keys=json.dumps(keys, ensure_ascii=False),
                        pop_values=np.stack([snapshot.pops[key] for key in keys]),
                        lag_indptr=lag.indptr, lag_targets=lag.targets, lag_counts=lag.counts, **arrays)
