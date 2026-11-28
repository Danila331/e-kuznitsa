"""Deterministic recommendations over an invented catalog and purchase history."""

import argparse
from collections import Counter
from dataclasses import dataclass
from itertools import permutations
import json


ALGORITHMS = ('sirius', 'copurchase', 'popularity')
TOPICS = {
    'auto': 'Любая связь',
    'backup': 'Резервное копирование',
    'module': 'Модули и расширения',
    'renew': 'Продление лицензии',
    'accessory': 'Совместимые аксессуары',
}


@dataclass(frozen=True)
class Product:
    name: str
    category: str
    audience: str
    art: str
    vendor: str
    license: str
    topic: str = 'auto'


PRODUCTS = {
    'meridian-mail': Product('Меридиан Почта', 'Корпоративная почта', 'b2b', 'mail', 'Меридиан', 'Для организаций'),
    'meridian-backup': Product('Архив Почты', 'Резервное копирование', 'b2b', 'backup', 'Меридиан', 'Подписка · 25 ящиков', 'backup'),
    'meridian-guard': Product('Почтовый Щит', 'Защита почты', 'b2b', 'security', 'Меридиан', 'Модуль · 25 ящиков', 'module'),
    'meridian-vault': Product('Почтовое Хранилище', 'Хранилище данных', 'b2b', 'storage', 'Меридиан', 'Модуль · 1 ТБ', 'module'),
    'polar-gateway': Product('Полюс Шлюз', 'Сетевое оборудование', 'b2b', 'network', 'Полюс', 'Для организаций'),
    'polar-monitor': Product('Полюс Мониторинг', 'Управление сетью', 'b2b', 'network', 'Полюс', 'Модуль · 10 узлов', 'module'),
    'polar-power': Product('Полюс Резерв', 'Сетевые аксессуары', 'b2b', 'storage', 'Полюс', 'Внешний модуль', 'accessory'),
    'polar-support': Product('Полюс Поддержка', 'Поддержка инфраструктуры', 'b2b', 'network', 'Полюс', 'Продление · 12 месяцев', 'renew'),
    'office-home': Product('Лист Офис Домашний', 'Офисные приложения', 'b2c', 'office', 'Лист', 'Для дома · 1 устройство'),
    'office-pdf': Product('Лист Редактор PDF', 'Офисные приложения', 'b2c', 'office', 'Лист', 'Модуль · 1 устройство', 'module'),
    'home-guard': Product('Контур Домашний', 'Защита устройств', 'b2c', 'security', 'Контур', 'Подписка · 3 устройства'),
    'home-backup': Product('Сейф Данных', 'Резервное копирование', 'b2c', 'backup', 'Сейф', 'Подписка · 100 ГБ', 'backup'),
    'office-renew': Product('Лист Офис · Продление', 'Офисные приложения', 'b2c', 'office', 'Лист', 'Продление · 12 месяцев', 'renew'),
    'coupon': Product('Подарочный сертификат', 'Сертификаты', 'b2b', 'office', 'Демо-каталог', 'Для организаций'),
}

SCENARIOS = [
    {'id': 'b2b-single', 'label': 'Одна покупка · корпоративная почта', 'audience': 'b2b', 'history': ['meridian-mail']},
    {'id': 'b2b-multi', 'label': 'Несколько покупок · инфраструктура', 'audience': 'b2b', 'history': ['meridian-mail', 'polar-gateway', 'meridian-guard']},
    {'id': 'b2c-single', 'label': 'Одна покупка · домашний офис', 'audience': 'b2c', 'history': ['office-home']},
    {'id': 'b2b-no-evidence', 'label': 'Одна покупка · нет подтверждённых связей', 'audience': 'b2b', 'history': ['coupon']},
    {'id': 'b2c-empty', 'label': 'Новый клиент · история пуста', 'audience': 'b2c', 'history': []},
]

# A customer can have several baskets. Popularity counts distinct demo customers.
PURCHASES = {
    'demo-a': [('meridian-mail', 'meridian-backup'), ('polar-gateway', 'polar-monitor')],
    'demo-b': [('meridian-mail', 'meridian-backup', 'meridian-guard')],
    'demo-c': [('meridian-mail', 'meridian-guard', 'polar-gateway')],
    'demo-d': [('meridian-mail', 'meridian-vault')],
    'demo-e': [('meridian-guard', 'polar-power'), ('polar-gateway', 'polar-power')],
    'demo-f': [('polar-gateway', 'polar-monitor'), ('polar-support',)],
    'demo-g': [('office-home', 'home-guard'), ('home-backup',)],
    'demo-h': [('office-home', 'office-pdf', 'home-guard')],
    'demo-i': [('office-home', 'office-pdf')],
    'demo-j': [('office-home', 'home-backup'), ('office-renew',)],
    'demo-k': [('coupon',)],
}


@dataclass(frozen=True)
class Edge:
    anchor: str
    target: str
    topic: str
    relation: str
    reason: str
    score: int


# These descriptions are authored fixture data, not findings about real products.
EDGES = (
    Edge('meridian-mail', 'meridian-backup', 'backup', 'Резервное копирование', 'Сохраняет копии почтовых ящиков «Меридиан Почта» и восстанавливает отдельные письма. Пакет рассчитан на 25 ящиков.', 100),
    Edge('meridian-mail', 'meridian-guard', 'module', 'Модуль защиты', 'Добавляет фильтрацию входящих писем и вложений к корпоративной почте «Меридиан».', 90),
    Edge('meridian-mail', 'meridian-vault', 'module', 'Расширение хранилища', 'Добавляет 1 ТБ для хранения архивных писем в корпоративной почте «Меридиан».', 85),
    Edge('polar-gateway', 'polar-monitor', 'module', 'Модуль мониторинга', 'Отслеживает доступность шлюза «Полюс» и загрузку до 10 сетевых узлов.', 98),
    Edge('polar-gateway', 'polar-power', 'accessory', 'Совместимый аксессуар', 'Внешний модуль подаёт резервное питание на шлюз «Полюс».', 94),
    Edge('polar-gateway', 'polar-support', 'renew', 'Продление поддержки', 'Добавляет 12 месяцев технической поддержки зарегистрированного шлюза «Полюс».', 76),
    Edge('office-home', 'office-pdf', 'module', 'Расширение редактора', 'Добавляет редактирование PDF в домашний пакет «Лист Офис» на одном устройстве.', 98),
    Edge('office-home', 'office-renew', 'renew', 'Продление подписки', 'Добавляет 12 месяцев к действующей домашней подписке «Лист Офис».', 85),
)

POPULARITY = Counter()
COPURCHASE = {key: Counter() for key in PRODUCTS}
for baskets in PURCHASES.values():
    POPULARITY.update(set().union(*baskets))
    for basket in baskets:
        for anchor, target in permutations(set(basket), 2):
            COPURCHASE[anchor][target] += 1


def parse_request(body, *, history_limit=30):
    if not isinstance(body, dict):
        raise ValueError('Требуется объект с параметрами.')
    audience = body.get('audience')
    history = body.get('history')
    algorithm = body.get('algorithm')
    topic = body.get('topic', 'auto')
    limit = body.get('limit')
    if audience not in ('b2b', 'b2c'):
        raise ValueError('Укажите тип клиента B2B или B2C.')
    if not isinstance(history, list) or len(history) > history_limit or not all(isinstance(key, str) and 0 < len(key) <= 200 for key in history):
        raise ValueError(f'Передайте список до {history_limit} идентификаторов покупок.')
    if algorithm not in ALGORITHMS:
        raise ValueError('Выберите алгоритм из списка.')
    if not isinstance(topic, str) or topic not in TOPICS:
        raise ValueError('Выберите тему из списка.')
    if type(limit) is not int or not 1 <= limit <= 3:
        raise ValueError('Лимит должен быть целым числом от 1 до 3.')
    return audience, tuple(dict.fromkeys(history)), algorithm, limit, topic


def public_topics():
    return [{'id': key, 'label': label} for key, label in TOPICS.items()]


def bootstrap():
    return {
        'mode': 'synthetic', 'algorithms': list(ALGORITHMS), 'liveSearch': False,
        'products': [{'id': key, 'name': p.name, 'category': p.category, 'audience': p.audience} for key, p in PRODUCTS.items()],
        'scenarios': SCENARIOS, 'topics': public_topics(),
    }


def card(key, relation, reason, source, anchor=None):
    product = PRODUCTS[key]
    result = {
        'id': key, 'name': product.name, 'category': product.category,
        'art': product.art, 'vendor': product.vendor, 'license': product.license,
        'reason': reason, 'relation': relation, 'sourceName': source,
    }
    if anchor is not None:
        result['anchorName'] = PRODUCTS[anchor].name
    return result


def recommend(audience, history, algorithm, limit, topic):
    if any(key not in PRODUCTS for key in history):
        raise ValueError('Указанная покупка отсутствует в демо-каталоге.')
    trace = [f'Сегмент {audience.upper()} · покупок в сценарии: {len(history)}.']
    items = []
    eligible = {
        key for key, p in PRODUCTS.items()
        if key not in history and p.audience == audience and (topic == 'auto' or p.topic == topic)
    }
    if algorithm == 'sirius' and history:
        edges = sorted(
            (edge for edge in EDGES if edge.anchor in history and edge.target in eligible and (topic == 'auto' or edge.topic == topic)),
            key=lambda edge: (-edge.score, edge.target, edge.anchor),
        )
        for edge in edges:
            if edge.target in eligible:
                items.append(card(edge.target, edge.relation, edge.reason, 'Правило синтетического каталога', edge.anchor))
                eligible.remove(edge.target)
        trace.append(f'Демо-правила каталога дали подходящих связей: {len(items)}. Фильтры учитывают аудиторию, тему и уже купленные товары.')
    elif algorithm == 'copurchase' and history:
        scores = Counter()
        for anchor in history:
            scores.update(COPURCHASE[anchor])
        for key in sorted(eligible & scores.keys(), key=lambda key: (-scores[key], -POPULARITY[key], key)):
            anchor = min(history, key=lambda ident: (-COPURCHASE[ident][key], ident))
            reason = f'Встречались вместе в демо-корзинах: {COPURCHASE[anchor][key]}. Это сигнал о совместной покупке.'
            items.append(card(key, 'Совместная покупка', reason, 'Синтетические корзины', anchor))
        trace.append(f'Найдено товаров из общих демо-корзин после фильтров: {len(items)}.')
    elif algorithm == 'popularity':
        for key in sorted(eligible & POPULARITY.keys(), key=lambda key: (-POPULARITY[key], key)):
            reason = f'Товар встречается в покупках демо-клиентов этого сегмента: {POPULARITY[key]}.'
            items.append(card(key, 'Популярность', reason, 'Синтетическая история продаж'))
        trace.append(f'В рейтинге популярности после фильтров осталось товаров: {len(items)}.')

    items = items[:limit]
    detail = ''
    if not items:
        detail = 'В сценарии пока нет покупок.' if not history else 'Для покупок и выбранной темы недостаточно оснований для рекомендации.'
    elif len(items) < limit:
        detail = 'Подошла только часть списка. Остальные позиции оставлены пустыми.'
    trace.append(f'Показано карточек: {len(items)} из {limit}.' + (f' {detail}' if detail else ''))
    return {
        'items': items, 'trace': trace, 'algorithm': algorithm, 'mode': 'synthetic',
        'status': 'found' if items else 'empty', 'detail': detail,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    scenarios = {scenario['id']: scenario for scenario in SCENARIOS}
    parser.add_argument('--scenario', choices=scenarios, default='b2b-single')
    parser.add_argument('--algorithm', choices=ALGORITHMS, default='sirius')
    parser.add_argument('--limit', choices=range(1, 4), type=int, default=3)
    parser.add_argument('--topic', choices=TOPICS, default='auto')
    args = parser.parse_args()
    case = scenarios[args.scenario]
    response = recommend(case['audience'], case['history'], args.algorithm, args.limit, args.topic)
    print(json.dumps(response, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
