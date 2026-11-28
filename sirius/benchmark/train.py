"""Обучение весов Sirius и сравнение одной модификации на доконтрольных окнах."""
import argparse
import gc
from collections import deque
from pathlib import Path

import numpy as np

from ranker import fit
from sirius import CUTOFF, WEIGHTS, emit, evaluation_set, load_input, load_weights, snapshot

SPLITS = ("2025-07-07", "2025-09-29", "2025-12-22", "2026-03-16", "2026-06-08", CUTOFF)
# Гипотеза задана до запуска: поскольку для B2C используется отдельное правило,
# исключаем B2C из обучающей выборки линейной модели и сохраняем остальные параметры.
# Оба окна должны показать положительную нижнюю 95% границу парного прироста в A/B2B.
# Число попаданий в B/B2B не должно снизиться ни в одном окне.


def pack(s, rows, until):
    future = evaluation_set(s, rows, until)
    features, truth, masks, b2b = [], [], [], []
    for client, target in future.items():
        history = s.history[client]
        valid = np.ones(s.n, bool)
        valid[list(history)] = False
        features.append(s.features(*s.clients[client], history))
        truth.append([sku in target for sku in s.ids])
        masks.append(valid)
        b2b.append(s.clients[client][0] == "B2B")
    return tuple(np.asarray(a) for a in (features, truth, masks, b2b)), list(future)


def b2b_metrics(s, data, clients, original, candidate):
    features, truth, _, is_b2b = data
    hits = {"A": [], "B": []}
    for z in np.flatnonzero(is_b2b):
        h = s.history[clients[z]]
        matched = tuple(int(truth[z, s.ret_top(features[z] @ w, h)].sum())
                        for w in (original, candidate))
        hits["A"].append(matched)
        if len(h) == 1:
            hits["B"].append(matched)
    result = {}
    for cohort, h in hits.items():
        values = np.array(h)
        base, challenger = map(int, values.sum(axis=0))
        delta = (values[:, 1]-values[:, 0])*100/3
        # Парные повторы одного набора клиентов в каждой оценке, фиксированное зерно.
        rng = np.random.default_rng(167)
        bootstrap = rng.choice(delta, (5000, len(h)), replace=True).mean(axis=1)
        lo, hi = np.quantile(bootstrap, [0.025, 0.975])
        result[cohort+"_B2B"] = dict(clients=len(h), sirius_hits=base,
            candidate_hits=challenger, sirius_precision_at_3_pct=round(100*base/(3*len(h)), 3),
            candidate_precision_at_3_pct=round(100*challenger/(3*len(h)), 3),
            delta_pp=round(float(delta.mean()), 3),
            paired_interval_95_pp=[round(float(lo), 3), round(float(hi), 3)])
    return result


def experiment(rows, profiles):
    training = deque(maxlen=3)
    windows = []
    for start, end in zip(SPLITS, SPLITS[1:]):
        s = snapshot(rows, profiles, start)
        data, clients = pack(s, rows, end)
        if len(training) == 3:
            base = fit([d[:3] for d in training])
            candidate = fit([tuple(a[d[3]] for a in d[:3]) for d in training])
            windows.append(dict(cutoff=start, target_through=end,
                                **b2b_metrics(s, data, clients, base, candidate)))
        training.append(data)
        del s
        gc.collect()
    passed = all(w["A_B2B"]["paired_interval_95_pp"][0] > 0 and
                 w["B_B2B"]["candidate_hits"] >= w["B_B2B"]["sirius_hits"]
                 for w in windows)
    return dict(candidate="fit_on_b2b_clients_only", excluded_sales_after=CUTOFF,
                windows=windows, passes_predeclared_rule=passed)


def retrain(rows, profiles):
    training = []
    for start, end in zip(SPLITS[2:-1], SPLITS[3:]):
        s = snapshot(rows, profiles, start)
        data, _ = pack(s, rows, end)
        training.append(data[:3])
        del s
        gc.collect()
    return fit(training)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("retrain", "validate"))
    parser.add_argument("xlsx", type=Path)
    parser.add_argument("--output", type=Path, help="JSON для validate или .npy для retrain")
    args = parser.parse_args()
    if args.output and args.output.resolve() in {WEIGHTS.resolve(), args.xlsx.resolve()}:
        parser.error("Укажите отдельный выходной файл.")
    if args.output and args.action == "retrain" and args.output.suffix != ".npy":
        parser.error("Укажите новое имя с расширением .npy.")
    rows, profiles = load_input(args.xlsx, through=CUTOFF)
    if args.action == "validate":
        emit(experiment(rows, profiles), args.output)
    else:
        fitted = retrain(rows, profiles)
        if args.output:
            np.save(args.output, fitted)
        released = load_weights()
        delta = np.abs(fitted - released)
        emit(dict(features=len(fitted), max_abs_diff=float(delta.max()),
                  matches_release_atol_1e_5=bool(np.allclose(fitted, released, atol=1e-5, rtol=0))), None)


if __name__ == "__main__":
    main()
