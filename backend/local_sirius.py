"""Opt-in adapter for a locally prepared Sirius instance."""

from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from itertools import islice
import json
import os
import re
from threading import Lock
from time import monotonic, sleep
from urllib.parse import urlsplit

from engine import parse_request, public_topics

LOCAL_HISTORY_LIMIT = 817
DEFAULT_WEEKS_AGO = 26

RELATIONS = {
    'backup': ('Резервное копирование', 'backup'),
    'renew': ('Продление', 'office'),
    'module': ('Дополнительный модуль', 'office'),
    'accessory': ('Совместимый аксессуар', 'network'),
    'integration': ('Интеграция', 'network'),
    'requires': ('Требуемый компонент', 'office'),
}
TRACE_STAGES = {
    'plan': 'План', 'query': 'Запрос', 'engine': 'Поисковик', 'found': 'Результат', 'read': 'Загрузка',
    'opened': 'Прочитана', 'skipped': 'Пропуск', 'extract': 'Извлечение', 'discard': 'Отклонено',
    'candidate': 'Кандидат', 'verify': 'Проверка', 'verified': 'Подтверждено',
}


class UpstreamError(Exception):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status = status


def valid_job_id(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_-]{16,64}', value) is not None


def upstream(path, body=None):
    # Fixed loopback plus direct HTTP avoids environment proxies and redirects.
    try:
        port = int(os.environ.get('SIRIUS_PORT', '8765'))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError as exc:
        raise UpstreamError(503, 'SIRIUS_PORT должен быть числом от 1 до 65535.') from exc
    connection = HTTPConnection('127.0.0.1', port, timeout=8)
    try:
        if body is None:
            connection.request('GET', path)
        else:
            data = json.dumps(body, ensure_ascii=False).encode()
            connection.request('POST', path, data, {'Content-Type': 'application/json'})
        response = connection.getresponse()
        raw = response.read(4 * 1024 * 1024 + 1)
        if len(raw) > 4 * 1024 * 1024 or response.getheader('Content-Type', '').split(';')[0] != 'application/json':
            raise UpstreamError(502, 'Локальный сервис Sirius вернул неожиданный ответ.')
        obj = json.loads(raw)
        if not 200 <= response.status < 300:
            code = response.status if 400 <= response.status < 500 else 503
            detail = str(obj.get('error', 'Ошибка локального Sirius.'))[:250] if isinstance(obj, dict) else 'Ошибка локального Sirius.'
            raise UpstreamError(code, detail)
        return obj
    except (OSError, HTTPException, UnicodeError, ValueError) as exc:
        raise UpstreamError(503, f'Локальный Sirius недоступен. Запустите движок на порту {port}.') from exc
    finally:
        connection.close()


def response(items, trace, status, detail=''):
    return {
        'items': items, 'trace': trace, 'algorithm': 'sirius', 'mode': 'local-sirius',
        'status': status, 'detail': detail,
    }


def https_link(record, field, result, target):
    value = record.get(field)
    if not isinstance(value, str):
        return
    try:
        parts = urlsplit(value)
    except ValueError:
        return
    if parts.scheme == 'https' and parts.hostname and parts.username is None and parts.password is None:
        result[target] = value


def offer(record, anchor, *, live):
    relation, art = RELATIONS.get(record.get('relation'), ('Сигнал Sirius', None))
    signal = record.get('explanation') or 'сигнал исторической модели'
    reason = record.get('condition') or 'См. фрагмент открытого источника.'
    result = {
        'id': str(record['id']), 'name': record['name'], 'category': 'Предложение Softline',
        'relation': relation, 'anchorName': anchor,
        'reason': reason if live else f'Основание в снимке Sirius: {signal}.',
        'sourceName': record.get('sourceTitle', 'Открытая документация') if live else 'Исторический снимок Sirius',
    }
    if record.get('sku'):
        result['sku'] = record['sku']
    if art:
        result['art'] = art
    if live:
        https_link(record, 'source', result, 'sourceUrl')
        if record.get('quote'):
            result['evidence'] = record['quote']
    elif isinstance(record.get('evidence_sources'), list):
        result['evidenceSources'] = record['evidence_sources']
    https_link(record, 'url', result, 'productUrl')
    return result


def trace_labels(events):
    lines = []
    for event in events:
        if not isinstance(event, dict) or not event.get('text'):
            continue
        text = f"{TRACE_STAGES.get(event.get('kind'), 'Поиск')} · {event['text']}"
        if event.get('kind') == 'engine' and event.get('errors'):
            problems = []
            for issue in event['errors'][:3]:
                issue = str(issue)
                code = re.search(r'HTTP (\d{3})', issue)
                if code:
                    problems.append('HTTP ' + code[1])
                elif 'органическ' in issue:
                    problems.append('нет органических результатов')
                elif 'timeout' in issue.lower() or 'timed out' in issue.lower():
                    problems.append('истекло время ожидания')
            if problems:
                text += ' (' + ', '.join(dict.fromkeys(problems)) + ')'
        lines.append(text)
    return lines


@dataclass(frozen=True)
class Job:
    anchor: str
    limit: int
    expires: float


class LocalSirius:
    def __init__(self):
        self.jobs = {}
        self.lock = Lock()

    def products(self):
        listing = upstream('/api/products')
        if not isinstance(listing, list):
            raise UpstreamError(502, 'Ожидается каталог локального Sirius.')
        return {item['sku']: item for item in listing}

    def example_product(self, listing, audience):
        # Pick a short-list example without fixing the product identity in the public code.
        products = (item for item in listing.values() if item['warm'] and item['preferred'] == audience)
        best, largest = None, -1
        for item in islice(products, 6):
            ranked = upstream('/api/sirius', {'sku': item['sku'], 'segment': audience, 'intent': 'auto'})
            count = len(ranked['cards'])
            if count > largest:
                best, largest = item, count
            if largest == 3:
                break
        return best

    def bootstrap(self):
        status = upstream('/api/status')
        if not isinstance(status, dict) or status.get('version') != 2:
            raise UpstreamError(502, 'Подключите локальный Sirius с API версии 2.')
        multiple = status.get('multiHistory') is True or status.get('release') == '2.2'
        listing = self.products()
        products = [
            {'id': item['sku'], 'name': item['title'], 'category': 'Каталог Softline',
             'article': item['article'], 'warm': bool(item['warm']), 'display': item['display']}
            for item in listing.values()
        ]
        scenarios = []
        for audience in ('B2B', 'B2C'):
            product = self.example_product(listing, audience)
            if product:
                scenarios.append({'id': f'local-{audience.lower()}', 'label': 'Одна покупка · ' + product['display'], 'audience': audience.lower(), 'history': [product['sku']]})
        cold = next((item for item in listing.values() if not item['warm']), None)
        if cold:
            scenarios.append({'id': 'local-cold', 'label': 'Холодный товар · ' + cold['display'], 'audience': cold['preferred'].lower(), 'history': [cold['sku']]})
        return {
            'mode': 'local-sirius', 'algorithms': ['sirius'], 'liveSearch': bool(status.get('live')), 'modelName': status.get('model'),
            'products': products, 'scenarios': scenarios, 'topics': public_topics(), 'multiHistory': multiple,
        }

    def prepare(self, audience, history, algorithm, topic, *, search_sku=None, history_ages=None):
        if algorithm != 'sirius':
            raise ValueError('Локальный Sirius поддерживает только метод Sirius.')
        history = tuple(dict.fromkeys(history))
        if not history:
            raise ValueError('Выберите купленный товар для расчёта Sirius.')
        listing = self.products()
        if any(sku not in listing for sku in history):
            raise ValueError('Выберите точный SKU локального каталога.')
        if search_sku is not None and (not isinstance(search_sku, str) or search_sku not in history):
            raise ValueError('Выберите товар для веб-поиска из истории покупок.')
        if history_ages is None:
            history_ages = {}
        if not isinstance(history_ages, dict) or not history_ages.keys() <= set(history):
            raise ValueError('Давность можно указать только для выбранных покупок.')
        if any(type(age) is not int or not 0 <= age <= 2**53 - 1 for age in history_ages.values()):
            raise ValueError('Давность покупки должна быть целым неотрицательным числом недель.')
        def age(sku):
            return history_ages.get(sku, DEFAULT_WEEKS_AGO)
        anchor = search_sku if search_sku is not None else min(history, key=lambda sku: (age(sku), sku))
        payload = {'segment': audience.upper(), 'intent': topic}
        if len(history) == 1 and age(history[0]) == DEFAULT_WEEKS_AGO:
            payload['sku'] = history[0]
        else:
            payload['history'] = [{'sku': sku, 'weeks_ago': age(sku)} for sku in history]
            payload['search_sku'] = anchor
        return payload, listing[anchor]['display']

    def recommend(self, audience, history, algorithm, limit, topic, *, search_sku=None, history_ages=None):
        if not history and algorithm == 'sirius':
            if search_sku is not None:
                raise ValueError('Выберите товар для веб-поиска из истории покупок.')
            return response([], ['История покупок пуста.'], 'empty', 'Выберите купленный товар для расчёта Sirius.')
        payload, anchor = self.prepare(audience, history, algorithm, topic, search_sku=search_sku, history_ages=history_ages)
        ranked = upstream('/api/sirius', payload)
        if not isinstance(ranked, dict) or not isinstance(ranked.get('cards'), list):
            raise UpstreamError(502, 'Локальный Sirius вернул неожиданный формат рекомендаций.')
        ranked_context = 'История покупок' if len(history) > 1 else anchor
        cards = [offer(item, ranked_context, live=False) for item in ranked['cards'][:limit]]
        trace = [f"Сегмент {audience.upper()} · источник расчёта: исторический снимок Sirius."]
        if topic != 'auto':
            trace.append('Выбранная тема применяется только при дополнительном веб-поиске.')
        if ranked['known']:
            trace.append(f"Sirius оценил кандидатов: {ranked['count']}. Найдено сигналов: {ranked['related']}.")
        trace.extend(f"Отклонено: {item['title']} · {item['reason']}." for item in ranked.get('rejected', []))
        trace.append(f'Показано карточек: {len(cards)} из {limit}.')
        detail = ''
        if not cards:
            detail = 'В обучающем срезе нет товаров из истории.' if not ranked['known'] else 'После проверки связей, наличия и аудитории подходящих предложений нет.'
        result = response(cards, trace, 'found' if cards else 'empty', detail)
        if isinstance(ranked.get('protocol_top3'), list):
            result['protocolTop3'] = ranked['protocol_top3']
        return result

    def run(self, audience, history, algorithm, limit, topic, *, mailboxes='', search_sku=None, history_ages=None):
        result = self.recommend(audience, history, algorithm, limit, topic, search_sku=search_sku, history_ages=history_ages)
        if result['items'] or not history:
            return result
        trace = [*result['trace'], 'Sirius не нашёл подходящих карточек. Запускаю проверку открытых источников.']
        try:
            job = self.search(audience, history, algorithm, limit, topic, mailboxes=mailboxes, search_sku=search_sku, history_ages=history_ages)
        except UpstreamError as exc:
            return {**result, 'trace': [*trace, str(exc)], 'status': 'error', 'detail': str(exc)}
        return {**result, 'trace': trace, 'searchId': job['id']}

    def search(self, audience, history, algorithm, limit, topic, *, mailboxes='', search_sku=None, history_ages=None):
        if mailboxes not in ('', '0', '5', '25'):
            raise ValueError('Для резервного копирования укажите 0, 5 или 25 почтовых ящиков.')
        payload, anchor = self.prepare(audience, history, algorithm, topic, search_sku=search_sku, history_ages=history_ages)
        if topic == 'backup' and mailboxes:
            payload['units'] = mailboxes
        reply = upstream('/api/search', payload)
        key = reply.get('id') if isinstance(reply, dict) else None
        if not valid_job_id(key):
            raise UpstreamError(502, 'Локальный Sirius не вернул корректный номер поиска.')
        now = monotonic()
        with self.lock:
            self.jobs = {ident: job for ident, job in self.jobs.items() if job.expires > now}
            if len(self.jobs) >= 32:
                del self.jobs[next(iter(self.jobs))]
            self.jobs[key] = Job(anchor, limit, now + 1800)
        return {'id': key}

    def job(self, key):
        with self.lock:
            job = self.jobs.get(key)
        if job is None or job.expires <= monotonic():
            raise UpstreamError(404, 'Этот поиск больше не доступен.')
        return job

    def progress(self, key):
        job = self.job(key)
        raw = upstream(f'/api/jobs/{key}')
        if not isinstance(raw, dict) or raw.get('status') not in ('running', 'finished'):
            raise UpstreamError(502, 'Локальный Sirius вернул неизвестное состояние поиска.')
        trace = trace_labels(raw.get('trace', []))
        final = None
        if raw['status'] == 'finished':
            result = raw['result']
            cards = [offer(item, job.anchor, live=True) for item in result['cards'][:job.limit]]
            state = 'found' if cards else 'error' if result['status'] in ('unavailable', 'error') else 'empty'
            final = response(cards, trace, state, result.get('detail', ''))
        return {'status': raw['status'], 'trace': trace, 'result': final}

    def cancel(self, key):
        self.job(key)
        return upstream('/api/cancel', {'id': key})


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Подбор Sirius с автоматической проверкой открытых источников.')
    parser.add_argument('--sku', action='append', default=[], help='Купленный SKU. Можно указать несколько раз.')
    parser.add_argument('--purchase', nargs=2, action='append', default=[], metavar=('SKU','WEEKS'),
                        help='Купленный товар с давностью в неделях. Можно повторять.')
    parser.add_argument('--search-sku', help='Товар из истории для дополнительного веб-поиска.')
    parser.add_argument('--audience', choices=('b2b', 'b2c'), required=True)
    parser.add_argument('--topic', choices=[topic['id'] for topic in public_topics()], default='auto')
    parser.add_argument('--limit', type=int, choices=range(1, 4), default=3)
    parser.add_argument('--mailboxes', choices=('0', '5', '25'), default='')
    args = parser.parse_args()
    adapter = LocalSirius()
    key = None
    try:
        if not args.sku and not args.purchase:
            raise ValueError('Укажите покупку через --sku или --purchase SKU WEEKS.')
        ages = {sku: DEFAULT_WEEKS_AGO for sku in args.sku}
        for sku, raw_age in args.purchase:
            age = int(raw_age)
            if not 0 <= age <= 2**53 - 1:
                raise ValueError('Давность должна быть неотрицательным числом недель.')
            ages[sku] = min(ages.get(sku, age), age)
        history = list(dict.fromkeys([*args.sku, *ages]))
        parameters = parse_request({'audience': args.audience, 'history': history, 'algorithm': 'sirius',
                                    'topic': args.topic, 'limit': args.limit}, history_limit=LOCAL_HISTORY_LIMIT)
        result = adapter.run(*parameters, mailboxes=args.mailboxes, search_sku=args.search_sku, history_ages=ages)
        key = result.get('searchId')
        if key:
            rank_trace = result['trace']
            deadline = monotonic() + 170
            while True:
                job = adapter.progress(key)
                if job['status'] == 'finished':
                    result = {**result, **job['result'], 'trace': [*rank_trace, *job['trace']]}
                    del result['searchId']
                    key = None
                    break
                if monotonic() >= deadline:
                    raise UpstreamError(504, 'Истекло время ожидания проверки источников.')
                sleep(0.75)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(result['status'] == 'error')
    except (ValueError, UpstreamError) as exc:
        parser.exit(1, f'{exc}\n')
    finally:
        if key:
            try:
                adapter.cancel(key)
            except UpstreamError:
                pass


if __name__ == '__main__':
    raise SystemExit(main())
