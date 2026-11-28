"""Portable aggregates required by Ranker. No account, transaction, or event rows."""
import json
from typing import BinaryIO

import numpy as np

if __package__:
    from .ranker import Ranker, week
else:
    from ranker import Ranker, week

VERSION = 1
COUNT_ARRAYS = ("co", "seq", "adj", "grpseq", "delays")
VALUE_ARRAYS = ("g", "latest", "cos", "ease", "time_stages", "is_renew", "text", "cross")


class ServingSnapshot(Ranker):
    def __init__(self, source: BinaryIO):
        with np.load(source, allow_pickle=False) as stored:
            if stored["version"].item() != VERSION:
                raise ValueError("Неизвестная версия агрегатов Sirius.")
            self.cutoff = stored["cutoff"].item()
            self.w = week(self.cutoff)
            self.ids = stored["ids"].tolist()
            self.idx = {sku: i for i, sku in enumerate(self.ids)}
            self.n = len(self.ids)
            for key in VALUE_ARRAYS:
                setattr(self, key, stored[key])
            for key in COUNT_ARRAYS:
                dtype = np.float32 if key == "delays" else np.float64
                setattr(self, key, stored[key].astype(dtype))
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
    keys = sorted(snapshot.pops, key=repr)
    np.savez_compressed(destination, version=VERSION, cutoff=snapshot.cutoff,
                        ids=snapshot.ids, pop_keys=json.dumps(keys, ensure_ascii=False),
                        pop_values=np.stack([snapshot.pops[key] for key in keys]), **arrays)
