"""Sparse four-week lag counts. Each row is an ordered (source SKU, bin) pair."""
from dataclasses import dataclass

import numpy as np


BINS = 28
_FLOAT32_INCREMENT_LIMIT = 2**24


@dataclass(frozen=True)
class LagHistogram:
    n: int
    indptr: np.ndarray
    targets: np.ndarray
    counts: np.ndarray

    def __post_init__(self):
        for array in (self.indptr, self.targets, self.counts):
            if array.ndim != 1 or array.dtype.kind != 'u':
                raise ValueError('Lag histogram arrays must be unsigned integer vectors.')
        if (self.indptr.size != self.n*BINS+1 or self.indptr[0] != 0
                or self.indptr[-1] != self.targets.size or self.targets.size != self.counts.size
                or np.any(self.indptr[1:] < self.indptr[:-1])
                or self.targets.max(initial=0) >= self.n
                or np.any(self.counts == 0) or self.counts.max(initial=0) > _FLOAT32_INCREMENT_LIMIT):
            raise ValueError('Invalid lag histogram shape, row pointers or counts.')

    def sum_range(self, source, lo, hi):
        """Return the legacy float32 reduction for inclusive delay bins lo..hi."""
        offset = int(source)*BINS
        bounds = slice(int(self.indptr[offset+lo]), int(self.indptr[offset+hi+1]))
        result = np.zeros(self.n, dtype=np.float32)
        # Bins are contiguous in storage and float32 accumulation follows their original order.
        np.add.at(result, self.targets[bounds], self.counts[bounds])
        return result

    @classmethod
    def _from_sorted(cls, n, rows, targets, counts):
        indptr = np.empty(n*BINS+1, dtype=np.min_scalar_type(targets.size))
        indptr[0] = 0
        np.cumsum(np.bincount(rows, minlength=n*BINS), out=indptr[1:])
        target_dtype = np.min_scalar_type(n-1)
        count_dtype = np.min_scalar_type(int(counts.max(initial=0)))
        return cls(n, indptr, targets.astype(target_dtype), counts.astype(count_dtype))

    @classmethod
    def from_events(cls, n, histogram):
        """Build CSR from counts keyed by ((source * BINS + bin) * n + target)."""
        keys = sorted(histogram)
        packed = np.asarray(keys, dtype=np.int64)
        # The legacy trainer counted by adding one to float32 cells, saturating at 2**24.
        counts = np.fromiter((min(histogram[key], _FLOAT32_INCREMENT_LIMIT) for key in keys),
                             dtype=np.uint32, count=len(keys))
        return cls._from_sorted(n, packed//n, packed%n, counts)

    @classmethod
    def from_legacy(cls, dense, n):
        """Migrate the compact integer array stored by NPZ v1 without expanding it to float32."""
        if dense.shape != (BINS, n, n) or dense.dtype.kind != 'u':
            raise ValueError('Invalid dense lag histogram in v1.')
        bins, sources, targets = np.nonzero(dense)
        rows = sources*BINS+bins
        order = np.lexsort((targets, rows))
        return cls._from_sorted(n, rows[order], targets[order], dense[bins, sources, targets][order])
