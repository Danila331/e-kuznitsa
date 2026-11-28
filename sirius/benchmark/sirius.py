"""Проверка Sirius на XLSX организаторов и персональная выдача по SKU."""
import argparse
import hashlib
import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from zipfile import BadZipFile

import numpy as np
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from ranker import DEFAULT_WEEKS, FEATURES, SEQUENCE, WEIGHTS, Snapshot, load_weights, purchase_age, segment_profile

CUTOFF = "2026-08-31"
METHODS = ("popularity", "copurchase", "sirius")
PERCENT = 100.0


def load_input(path, through=None):
    """Читаем только поля продаж и признаки профиля, используемые моделью."""
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = []
        for row in book["Продажи"].iter_rows(min_row=2, max_col=7, values_only=True):
            order, client, raw_day, item, article, title, family = row
            day = raw_day.strftime("%Y-%m-%d") if isinstance(raw_day, date) else raw_day
            if through is None or day <= through:
                rows.append((order, client, day, item, article, title, family))
        profiles = {row[0]: tuple(row[1:5]) for row in
                    book["Клиенты"].iter_rows(min_row=2, max_col=5, values_only=True)}
    finally:
        book.close()
    if not rows:
        raise ValueError("В выбранном периоде нет продаж.")
    return rows, profiles


def snapshot(rows, profiles, cutoff=CUTOFF):
    return Snapshot(cutoff, [row for row in rows if row[2] <= cutoff], profiles)


def evaluation_set(s, rows, until=None):
    """Сюда попадают и новые цели, которых ещё не было в обучающем каталоге."""
    future = defaultdict(set)
    for _, client, day, item, *_ in rows:
        if client in s.history and s.cutoff < day and (until is None or day <= until):
            if s.idx.get(item) not in s.history[client]:
                future[client].add(item)
    return {client: future[client] for client in sorted(future)}


def rank(s, profile, history, weights):
    _, scores = s.score(profile, history, weights)
    return s.ret_top(scores, history)


def baselines(s, history):
    joint = s.co[list(history)].sum(axis=0)
    return {
        "popularity": s.ret_top(s.pop, history),
        "copurchase": s.ret_top(np.where(joint > 0, joint, -np.inf), history),
    }


def summarize(observations):
    n = len(observations)
    hits = sum(item[0] for item in observations)
    variants = sum(item[1] for item in observations)
    filled = sum(item[2] > 0 for item in observations)
    full = sum(item[2] == 3 for item in observations)

    def pct(numer, denom):
        return round(PERCENT * numer / denom, 3) if denom else None

    return dict(clients=n, hits=hits, precision_at_3_pct=pct(hits, 3*n),
                filled_clients=filled, fill_rate_pct=pct(filled, n),
                full_top3_clients=full, full_top3_pct=pct(full, n),
                variant_hits=variants, new_group_hits=hits-variants,
                variant_share_pct=pct(variants, hits))


def benchmark(s, rows, weights):
    future = evaluation_set(s, rows)
    observations = defaultdict(list)
    for client, targets in future.items():
        h = s.history[client]
        profile = s.clients[client]
        own_groups = {s.g[i] for i in h}
        predictions = baselines(s, h)
        predictions["sirius"] = rank(s, profile, h, weights)
        for method, rec in predictions.items():
            if len(rec) != len(set(rec)) or set(rec).intersection(h):
                raise ValueError("Получен повтор SKU в выдаче или рекомендация уже купленного SKU.")
            matched = [i for i in rec if s.ids[i] in targets]
            counts = (len(matched), sum(s.g[i] in own_groups for i in matched), len(rec))
            for cohort in (("A", "B") if len(h) == 1 else ("A",)):
                for segment in ("all", profile[0]):
                    observations[cohort, segment, method].append(counts)
    metrics = []
    no_copurchase = []
    for cohort in ("A", "B"):
        for segment in ("all", "B2B", "B2C"):
            for method in METHODS:
                values = observations[cohort, segment, method]
                metrics.append(dict(cohort=cohort, segment=segment, method=method,
                                    **summarize(values)))
            missed = [agent for basket, agent in zip(observations[cohort, segment, "copurchase"],
                                                      observations[cohort, segment, "sirius"])
                      if basket[2] == 0]
            no_copurchase.append(dict(cohort=cohort, segment=segment, **summarize(missed)))
    return metrics, no_copurchase


def top3_history(s, segment, purchases, weights, cold_fallback=False, titles=None):
    purchases = tuple(purchases)
    if not purchases:
        raise ValueError("Укажите хотя бы одну покупку.")
    if titles is not None and any(sku not in titles for sku, _ in purchases):
        raise ValueError("Указан неизвестный item_id из листа Продажи.")
    history = s.purchase_history(purchases)
    items = [dict(item_id=sku, weeks_ago=weeks, known=sku in s.idx) for sku, weeks in purchases]
    output = dict(as_of=s.cutoff, segment=segment, purchases=items)
    if not history:
        if not cold_fallback:
            raise ValueError(f"Товары отсутствуют в истории до {s.cutoff}. "
                             "Укажите --cold-fallback для выдачи популярных товаров сегмента.")
        candidates = s.ret_top(s.pops[segment], history)
        return dict(output, mode="cold_segment_popularity", fallback_top3=[
            dict(position=pos, item_id=s.ids[i], title=s.info[s.ids[i]][0],
                 segment_buyers=int(s.pops[segment][i]))
            for pos, i in enumerate(candidates, start=1)])
    profile = segment_profile(segment)
    recommendations = []
    for pos, i in enumerate(rank(s, profile, history, weights), start=1):
        item = s.ids[i]
        evidence = {s.ids[source]: dict(buyers_who_bought_later=int(s.seq[source, i]),
                       common_baskets=int(s.co[source, i]), same_product_group=bool(s.g[source] == s.g[i]),
                       title_cosine=round(float(s.text[source, i]), 3)) for source in sorted(history)}
        later = any(entry['buyers_who_bought_later'] for entry in evidence.values())
        if segment == "B2C":
            reason = "Переход в более позднюю неделю" if later else "Популярность при равенстве оценок перехода"
        else:
            reason = "Позиция по взвешенной сумме 22 признаков"
        recommendations.append(dict(position=pos, item_id=item, title=s.info[item][0],
                                    reason=reason, evidence_by_purchase=evidence))
    return dict(output, protocol_top3=recommendations)


def top3(s, segment, sku, weeks, weights, cold_fallback=False):
    data = top3_history(s, segment, [(sku, weeks)], weights, cold_fallback)
    del data['purchases']
    data.update(owned_item_id=sku, weeks_ago=weeks)
    if sku in s.idx:
        data['owned_title'] = s.info[sku][0]
        for item in data['protocol_top3']:
            item['evidence'] = item.pop('evidence_by_purchase')[sku]
    return data


def emit(data, output):
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if output:
        output.write_text(text+"\n", encoding="utf-8")
    else:
        print(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest="cmd", required=True)
    bench = cmds.add_parser("benchmark", help="Когорты и сравнение с обоими baseline")
    rec = cmds.add_parser("recommend", help="Протокольный Top-3 по истории покупок")
    for cmd in (bench, rec):
        cmd.add_argument("xlsx", type=Path, help="Путь к исходному XLSX v5")
        cmd.add_argument("--output", type=Path, help="Сохранить JSON по этому пути")
    rec.add_argument("--segment", choices=("B2B", "B2C"), required=True)
    mode = rec.add_mutually_exclusive_group(required=True)
    mode.add_argument("--sku", help="Одна покупка, item_id из листа Продажи")
    mode.add_argument("--purchase", action="append", nargs=2, metavar=("SKU", "WEEKS"),
                      help="Покупка и её давность в неделях. Можно повторять.")
    rec.add_argument("--weeks-ago", type=int, help="Давность покупки для --sku, по умолчанию 26 недель")
    rec.add_argument("--cold-fallback", action="store_true",
                     help="Для SKU без истории показать популярное в сегменте")
    args = parser.parse_args()
    try:
        if args.output and args.output.resolve() == args.xlsx.resolve():
            raise ValueError("Для результата укажите отдельный JSON-файл.")
        single = args.cmd == "recommend" and args.sku is not None
        through = CUTOFF if single else None
        rows, profiles = load_input(args.xlsx, through)
        s = snapshot(rows, profiles)
        weights = load_weights()
        if args.cmd == "benchmark":
            metrics, no_copurchase = benchmark(s, rows, weights)
            data = dict(train_through=CUTOFF, test_through=max(r[2] for r in rows),
                        workbook_sha256=hashlib.sha256(args.xlsx.read_bytes()).hexdigest(),
                        weights_sha256=hashlib.sha256(WEIGHTS.read_bytes()).hexdigest(),
                        train_catalog_size=s.n, metrics=metrics,
                        sirius_when_copurchase_empty=no_copurchase)
        elif single:
            weeks = DEFAULT_WEEKS if args.weeks_ago is None else args.weeks_ago
            data = top3(s, args.segment, args.sku, weeks, weights, args.cold_fallback)
        else:
            if args.weeks_ago is not None:
                raise ValueError("Для --purchase укажите давность отдельно для каждого SKU.")
            purchases = [(sku, purchase_age(int(age))) for sku, age in args.purchase]
            titles = {row[3]: row[5] for row in rows}
            data = top3_history(s, args.segment, purchases, weights, args.cold_fallback, titles)
        emit(data, args.output)
    except (OSError, KeyError, ValueError, InvalidFileException, BadZipFile) as exc:
        parser.exit(2, f"Ошибка: {exc}\n")


if __name__ == "__main__":
    main()
