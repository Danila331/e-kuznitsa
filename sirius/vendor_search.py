"""Live sitemap discovery across independently maintained first-party catalogs."""
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from datetime import datetime, timezone
from http.client import HTTPException
from threading import Lock
from urllib.parse import unquote
from xml.etree import ElementTree
import re
import time

from netsearch import fetch, host, https_url, read_page, words

BOT = 'SiriusCatalogBot'
AGENT = f'{BOT}/1.0'
ENGINE = 'Карты сайтов производителей'
# Canonical sites and their explicit aliases. Every site is searched for every query.
SITES = (
    ('softline.ru', 'www.softline.ru'),
    ('cyberprotect.ru', 'www.cyberprotect.ru'),
    ('www.rubackup.ru', 'rubackup.ru'),
    ('docs.rubackup.ru',),
    ('ascon.ru', 'www.ascon.ru'),
    ('astra.ru', 'www.astra.ru'),
    ('nanocad.ru', 'www.nanocad.ru'),
    ('www.kaspersky.ru', 'kaspersky.ru'),
    ('myoffice.ru', 'www.myoffice.ru'),
    ('r7-office.ru', 'www.r7-office.ru'),
    ('www.basealt.ru', 'basealt.ru'),
    ('postgrespro.ru', 'www.postgrespro.ru'),
)
SCOPE = {domain: site for site in SITES for domain in site}
TTL = 6 * 3600
RETRY_TTL = 180
ACCESS_REFUSED = {'HTTP 401', 'HTTP 403', 'HTTP 429'}
CATALOG_BUDGET = 11
MAX_MAPS = 18
MAX_ENTRIES = 22_000
MAX_REDIRECTS_IN_BUDGET = 4  # network reader independently enforces this limit
POOL = ThreadPoolExecutor(max_workers=len(SITES), thread_name_prefix='vendor-sitemap')
LOCKS = {site: Lock() for site in SITES}
CACHE = {}
STOP = set('лицензия право использование программное обеспечение система продукт компания решение про для по на по купить license software the of to pro edition стандартный версия совместимость совместимый документация'.split())
TECH = re.compile(r'(?:compat|support|integr|podderzh|sovmestim|tehnologi|texnolog|solution|reshen|compatib|plugin|add-on|module|modul|модул|совместим|интеграц|поддерж)', re.I)
TRANSLIT = dict(zip('абвгдежзийклмнопрстуфхцчшщъыьэюя',
                    'a b v g d e zh z i y k l m n o p r s t u f kh ts ch sh shch - y - e yu ya'.split()))
TRANSLIT = {ord(letter): value.replace('-', '') for letter, value in TRANSLIT.items()}


@dataclass(frozen=True)
class Robots:
    rules: tuple = ()
    maps: tuple = ()

    def allows(self, url):
        path = https_url(url).path or '/'
        matches = [(length, allowed) for pattern, length, allowed in self.rules if pattern.match(path)]
        return max(matches, default=(0, True))[1]


@dataclass(frozen=True)
class Entry:
    url: str
    title: str
    terms: frozenset


@dataclass(frozen=True)
class Index:
    entries: tuple
    errors: tuple
    robots: dict
    created: str
    expires: float


def site_url(url, site):
    try:
        parts = https_url(url)
        return parts.hostname in site and not parts.query and not parts.fragment and len(url) <= 1000
    except ValueError:
        return False


def robots_parse(body):
    groups, agents, rules, maps = [], [], [], []
    for line in body.splitlines():
        key, sep, value = line.partition('#')[0].partition(':')
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == 'sitemap':
            maps.append(value)
        elif key == 'user-agent':
            if rules:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(value.lower())
        elif agents and key in ('allow', 'disallow') and len(value) <= 500:
            rules.append((value, key == 'allow'))
    groups.append((agents, rules))
    selected = [rules for names, rules in groups if BOT.lower() in names]
    if not selected:
        selected = [rules for names, rules in groups if '*' in names]
    compiled = []
    for rules in selected:
        for value, allowed in rules:
            if not value:
                continue
            end = value.endswith('$')
            path = value[:-1] if end else value
            expr = '.*'.join(map(re.escape, path.split('*'))) + ('$' if end else '')
            compiled.append((re.compile(expr), len(path.replace('*', '')), allowed))
    return Robots(tuple(compiled), tuple(maps))


def map_entries(body):
    if re.search(r'<!\s*(?:DOCTYPE|ENTITY)', body, re.I):
        raise ValueError('Неподдерживаемое объявление в XML')
    root = ElementTree.fromstring(body)
    kind = root.tag.rsplit('}', 1)[-1]
    if kind not in ('sitemapindex', 'urlset'):
        raise ValueError('Сайт не опубликовал XML-карту')
    tag = 'sitemap' if kind == 'sitemapindex' else 'url'
    for node in root.findall(f'{{*}}{tag}'):
        url = node.findtext('{*}loc', '').strip()
        title = node.findtext('{*}title', '').strip()[:210]
        if url:
            yield kind, url, title


def url_key(url):
    parts = https_url(url)
    return parts.hostname.removeprefix('www.'), unquote(parts.path).rstrip('/')


def make_entry(url, title):
    path = unquote(https_url(url).path)
    slug = path.rstrip('/').rsplit('/', 1)[-1].replace('-', ' ').replace('_', ' ')
    return Entry(url, title or slug[:210] or host(url), frozenset(words(title + ' ' + path)))


def load_index(site):
    started = time.monotonic()
    cached = CACHE.get(site)
    if cached is not None and started < cached.expires:
        return cached
    with LOCKS[site]:
        cached = CACHE.get(site)
        if cached is not None and time.monotonic() < cached.expires:
            return cached
        result = collect(site, started + CATALOG_BUDGET)
        CACHE[site] = result
        return result


def collect(site, deadline):
    errors, entries, policies = [], {}, {}
    primary = site[0]

    def request(url, *, allow_url, limit, allow_gzip=False):
        remaining = deadline - time.monotonic()
        if remaining < .1:
            raise TimeoutError('Исчерпан лимит времени сканирования карты')
        return fetch(url, limit=limit, timeout=min(2.5, remaining / MAX_REDIRECTS_IN_BUDGET),
                     user_agent=AGENT, allow_url=allow_url, allow_gzip=allow_gzip)

    def policy(domain):
        if domain in policies:
            return policies[domain]
        url = f'https://{domain}/robots.txt'
        try:
            body, final = request(url, allow_url=lambda u: site_url(u, site)
                                  and https_url(u).path == '/robots.txt', limit=500_000)
            if body.lstrip('\ufeff \r\n').startswith('<'):
                raise ValueError('Сервер вернул HTML вместо robots.txt')
            value = robots_parse(body.lstrip('\ufeff'))
            policies[host(final)] = value
        except (OSError, HTTPException, LookupError, ValueError) as exc:
            if str(exc) in ('HTTP 404', 'HTTP 410'):
                value = Robots()
            else:
                errors.append(f'{domain}/robots.txt: {exc}')
                value = None
        policies[domain] = value
        return value

    def allowed(url):
        if not site_url(url, site):
            return False
        value = policy(host(url))
        return value is not None and value.allows(url)

    root = policy(primary)
    if root is not None:
        pending = deque(root.maps or (f'https://{primary}/sitemap.xml',))
        seen = set()
        while pending and len(seen) < MAX_MAPS and len(entries) < MAX_ENTRIES and time.monotonic() < deadline:
            url = pending.popleft()
            if not site_url(url, site) or url in seen:
                continue
            seen.add(url)
            try:
                body, _ = request(url, allow_url=allowed, limit=5_000_000, allow_gzip=True)
                for kind, item, title in map_entries(body):
                    if not site_url(item, site):
                        continue
                    if kind == 'sitemapindex':
                        pending.append(item)
                    elif len(entries) < MAX_ENTRIES and allowed(item):
                        key = url_key(item)
                        if key not in entries:
                            entries[key] = make_entry(item, title)
            except (OSError, HTTPException, LookupError, ValueError, ElementTree.ParseError) as exc:
                errors.append(f'{primary}{https_url(url).path}: {exc}')
                if str(exc) in ACCESS_REFUSED:
                    # Keep the explicit refusal and wait for the normal refresh window.
                    entries.clear()
                    policies = {domain: None for domain in site}
                    break
        if pending:
            errors.append(f'{primary}: часть карт не прочитана в пределах лимита')
        if not entries and not errors:
            errors.append(f'{primary}: карта не содержит публичных HTTPS-страниц')
    created = datetime.now(timezone.utc).isoformat(timespec='seconds')
    return Index(tuple(entries.values()), tuple(x[:170] for x in errors[:4]), policies, created,
                 time.monotonic() + (TTL if entries else RETRY_TTL))


def token_groups(text):
    return tuple(frozenset((term, term.translate(TRANSLIT))) for term in dict.fromkeys(words(text))
                 if len(term) >= 2 and term not in STOP and not term.isdecimal())


def rank(entries, name, queries, limit):
    anchor = token_groups(name)
    if not anchor:
        return []
    purpose = token_groups(' '.join(queries))
    counts = Counter()
    ranked = []
    for entry in entries:
        hits = [group for group in anchor if group & entry.terms]
        if len(hits) < min(2, len(anchor)):
            continue
        path = https_url(entry.url).path
        technical = any(TECH.search(term) for term in entry.terms) or bool(TECH.search(path))
        score = (len(hits) == len(anchor), len(hits), technical,
                 sum(bool(group & entry.terms) for group in purpose),
                 not bool(re.search(r'/(?:news|press|event|blog|vacanc)', path)), -len(path))
        ranked.append((score, entry))
    out = []
    seen = set()
    for _, entry in sorted(ranked, key=lambda row: row[0], reverse=True):
        domain = host(entry.url).removeprefix('www.')
        key = url_key(entry.url)
        if counts[domain] >= 4 or key in seen:
            continue
        counts[domain] += 1
        seen.add(key)
        out.append(dict(url=entry.url, title=entry.title))
        if len(out) == limit:
            break
    return out


def search_vendor_pages(name, queries, limit=10):
    jobs = {POOL.submit(load_index, site): site for site in SITES}
    done, pending = wait(jobs, timeout=CATALOG_BUDGET + 1)
    errors = []
    for job in pending:
        job.cancel()
        errors.append(f'{jobs[job][0]}: карта не успела загрузиться')
    entries, sources = [], []
    for job in sorted(done, key=lambda item: SITES.index(jobs[item])):
        site = jobs[job]
        index = job.result()
        entries.extend(index.entries)
        errors.extend(index.errors)
        if index.entries:
            sources.append(dict(host=site[0], urls=len(index.entries), checkedAt=index.created))
    return dict(engine=ENGINE, results=rank(entries, name, queries, limit), errors=errors,
                indexed=len(entries), sources=sources)


def read_vendor_page(row):
    site = SCOPE.get(host(row['url']))
    if site is None:
        return dict(row, error='Издатель отсутствует в списке публичных источников')
    # Read content live. The cached record contains URL/title metadata and robots policy only.
    index = load_index(site)
    policies = index.robots

    def allowed(url):
        if not site_url(url, site):
            return False
        policy = policies.get(host(url))
        return policy is not None and policy.allows(url)

    return read_page(row, allow_url=allowed, user_agent=AGENT, timeout=4)
