"""Read the packaged product register, native Sirius scores and indexed Softline offers."""
from pathlib import Path
from collections import Counter, defaultdict
from contextlib import closing
from functools import lru_cache
from io import BytesIO
import os,sqlite3,re

from benchmark.ranker import DEFAULT_WEEKS, FEATURES, SEQUENCE, load_weights, segment_profile
from benchmark.serving import ServingSnapshot
from netsearch import words
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('SIRIUS_CATALOG', ROOT/'data'/'catalog.sqlite3')).expanduser().resolve()
def connect():
    con=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)
    con.row_factory=sqlite3.Row
    return con
@lru_cache(maxsize=1)
def products():
    with connect() as con:
        return {r['sku']:dict(r) for r in con.execute('select * from product order by sku')}
@lru_cache(maxsize=1)
def scoring_model():
    with connect() as db:
        aggregate = db.execute('select aggregate from ranking_snapshot').fetchone()['aggregate']
    return ServingSnapshot(BytesIO(aggregate)), load_weights()


class OwnedOffers:
    """Match paid SKUs and their explicitly identified store offers."""
    def __init__(self, owned):
        self.ids = {row['mapped'] for row in owned if row['mapped']}
        self.codes = {code.strip().casefold() for row in owned
                      for code in (row['sku'], row['article']) if code}
        self.names = {' '.join(row['title'].casefold().split()) for row in owned if not row['article']}

    def matches(self, offer):
        return (offer['id'] in self.ids or (offer['sku'] or '').strip().casefold() in self.codes
                or ' '.join(offer['name'].casefold().split()) in self.names)


def rank(sku, segment):
    return rank_history(((sku, DEFAULT_WEEKS),), segment)


def relation_sources(snapshot, history, candidate, products_by_id):
    evidence = []
    for source in sorted(history):
        later = int(snapshot.seq[source, candidate])
        baskets = int(snapshot.co[source, candidate])
        similarity = float(snapshot.text[source, candidate])
        names_match = similarity >= .7
        if not (later or baskets or names_match):
            continue
        item_id = snapshot.ids[source]
        evidence.append(dict(item_id=item_id, name=products_by_id[item_id]['display'],
                             later_buyers=later, shared_baskets=baskets,
                             title_similarity=round(similarity, 3), similar=names_match))
    evidence.sort(key=lambda edge: (-edge['later_buyers'], -edge['shared_baskets'], -edge['title_similarity'], edge['item_id']))
    return evidence


def rank_history(purchases, segment):
    purchases = tuple(purchases)
    index = products()
    owned = [index[sku] for sku in {sku for sku, _ in purchases}]
    sn, weights = scoring_model()
    history = sn.purchase_history(purchases)
    if not history:
        return dict(known=False, known_count=0, count=0, related=0, protocol_top3=[], cards=[], rejected=[])

    feat, scores = sn.score(segment_profile(segment), history, weights)
    flags = ((feat[:, SEQUENCE] > 0).astype('uint8')
             + 2 * (feat[:, FEATURES.index('basket')] > 0).astype('uint8')
             + 4 * (feat[:, FEATURES.index('title')] >= .49).astype('uint8'))
    ranked = sn.ret_top(scores, history, sn.n)
    protocol = [dict(item_id=sn.ids[j], title=index[sn.ids[j]]['title']) for j in ranked[:3]]
    candidates = [j for j in ranked if flags[j]]
    cards, rejected, families, shown = [], [], set(), set()
    excluded = OwnedOffers(owned)
    audience = 'Юрлицо' if segment == 'B2B' else 'Физлицо'
    with connect() as db:
        for j in candidates:
            i = index[sn.ids[j]]
            o = db.execute('select * from offer where id=?', (i['mapped'],)).fetchone()
            reason = ''
            if i['mapped'] in excluded.ids or (o and excluded.matches(o)):
                reason = 'Та же карточка, что у купленного SKU'
            elif i['invoice']:
                reason = 'Помесячная позиция'
            elif not i['mapped']:
                reason = 'Нет однозначной карточки'
            elif not o or not o['available']:
                reason = 'Предложение недоступно'
            elif audience not in o['audience'].split(','):
                reason = 'Не подтверждена аудитория'
            elif i['family'] in families:
                reason = 'Семейство уже представлено'
            elif o['id'] in shown:
                reason = 'Карточка уже представлена'
            if reason:
                if len(rejected) < 5:
                    rejected.append(dict(title=i['title'], reason=reason))
                continue
            families.add(i['family'])
            shown.add(o['id'])
            why = [label for bit, label in [(1, 'Покупали позже'), (2, 'Встречались в корзине'),
                                            (4, 'Похожее название')] if flags[j] & bit]
            cards.append(dict(id=o['id'], name=o['name'], url=o['url'], sku=o['sku'],
                              explanation=' · '.join(why),
                              evidence_sources=relation_sources(sn, history, j, index)))
            if len(cards) == 3:
                break
    return dict(known=True, known_count=len(history), count=len(ranked), related=len(candidates),
                protocol_top3=protocol, cards=cards, rejected=rejected)


STOP=set('лицензия лицензии лицензий лицензирование для на по программное программного обеспечение право использования программа electronic edition russian license softline официальный product версия версии полная полный базовая основная купить решение решения совместимый совместимость продление дополнение расширение модуль русская языке windows основания подписка бессрочная месяцев рабочих мест количество производителя для бизнеса компании software business комплект системы интеграция поддержка данные данных сервис система оборудование подходят компании'.split())
def terms(text):
    return list(dict.fromkeys(x for x in words(text) if len(x)>=2 and not x.isdigit() and x not in STOP))
def offers_for(target,segment,anchor,extra=''):
    tokens=terms(target)[:6]
    if not tokens:return []
    prefix=lambda w:'"'+w.replace('"','')+'"'
    with connect() as db:
        rows=[]
        for logic in [' AND ',' OR ']:
            q='('+logic.join(prefix(w)+('*' if len(w)>=4 else '') for w in tokens)+')'
            if extra:q+=' AND '+prefix(extra)+'*'
            rows=db.execute('select o.*,bm25(search) as relevance from search join offer o on search.rowid=o.rowid where search match ? and instr(o.audience,?)>0 and o.id!=? order by relevance limit 650',(q,'Юрлицо' if segment=='B2B' else 'Физлицо',anchor.get('mapped') or '')).fetchall()
            if rows:break
    return [dict(r) for r in rows if r['sku']!=anchor['sku'] and not (anchor['article'] and r['sku']==anchor['article'])]

def lex(text):
    return re.findall(r'[A-Za-zА-Яа-яЁё0-9]+',text)
def key_token(w):
    w=w.casefold().replace('ё','е')
    # A short Russian prefix also matches inflected product names in documents.
    if not re.fullmatch('[а-я]+',w):return w
    for ending in ('иями','ами','ями','ого','ему','ыми','ими','ов','ев','ах','ях','а','у','ы','е','и'):
        if w.endswith(ending) and len(w)-len(ending)>=4:return w[:-len(ending)]
    return w
COMMON={key_token(w) for w in (STOP|set('пользователь почтовый ящик база станция сервер средства сервис корпоративный образовательный коммерческий защита данные резервное копирование подписка информационная безопасность персональный расширенная редакция защита электронная сертификат доступ техническая рабочая устройство сетевой интернет поставка операционная система одном лицензирование использование программное обеспечение почта почтового ящика security edition стандартный cloud server office platform windows резервных копий резервная копия восстановление защита вашего вашей клиентов программного работы системы позволяет создание предназначен поддержка поддерживает mobile management центр рабочем месте процессорное ядро'.split()))}
COMMON.update(key_token(w) for w in ('до от из на для при за без под над ваш всех активация цифровая обновление обновлений обновления лицензирование лицензировать обновить расширение переход базовая базовый поддержка поддержание сопровождение компонент набор комплект версия серверный коммерческая поставка разовая после использовать закупка решения варианты модель пакет помощью помощью учетную запись технологии хранение аппаратный enterprise professional protection pro russian network system data exchange std полное права лицензий удаленный client content online integration pack protection security desktop standard advanced количество безопасности').split())
def specific(label):
    ts=lex(label)
    return bool(ts) and all(key_token(w) not in COMMON and len(w)>1 for w in ts) and any(
        len(w)>=4 and (w[0].isupper() or any(c.isdigit() for c in w)) for w in ts)
def exact_name(text,label):
    a=list(map(key_token,lex(text)));b=list(map(key_token,lex(label)))
    return bool(b) and any(a[i:i+len(b)]==b for i in range(max(0,len(a)-len(b)+1)))
def offer_phrases(title, url):
    tokens = lex(title.split('(')[0][:170])[:11]
    vendor = url.split('/')[3].lower()
    for j, token in enumerate(tokens):
        for n in (1, 2, 3):
            chunk = tokens[j:j+n]
            if len(chunk) != n:
                continue
            keys = tuple(map(key_token, chunk))
            label = ' '.join(chunk)
            if not specific(label) or any(key.isdigit() for key in keys):
                continue
            if n == 1 and (len(token) < 5 or token.islower() or
                           (not re.search('[A-Za-z]', token) and len(re.findall('[А-Я]', token)) < 2)):
                continue
            if n > 1 and any(len(key) < 2 for key in keys):
                continue
            yield keys, (label, vendor)


def lexicon_counts(offers):
    groups = defaultdict(Counter)
    for title, url in offers:
        for keys, variant in offer_phrases(title, url):
            groups[keys][variant] += 1
    return groups


def canonical_lexicon(offers):
    # Counter insertion order preserves the legacy first-seen winner on equal counts.
    return {key: max(counts, key=counts.get) for key, counts in lexicon_counts(offers).items()}


def install_lexicon(db):
    index = canonical_lexicon(db.execute('select name,url from offer order by rowid'))
    db.execute('create table offer_lexicon_v1(phrase text primary key, label text not null, '
               'vendor text not null) without rowid')
    db.executemany('insert into offer_lexicon_v1 values (?,?,?)',
                   ((' '.join(key), label, vendor) for key, (label, vendor) in index.items()))
    return len(index)


@lru_cache(maxsize=1)
def lexicon():
    with closing(connect()) as db:
        exists = db.execute("select 1 from sqlite_master where type='table' and name='offer_lexicon_v1'").fetchone()
        if exists is None:
            return canonical_lexicon(db.execute('select name,url from offer order by rowid'))
        return {tuple(phrase.split(' ')): (label, vendor)
                for phrase, label, vendor in db.execute('select phrase,label,vendor from offer_lexicon_v1')}

def mentions(text,anchor,pagehost):
    tokenized=lex(text);keys=list(map(key_token,tokenized))
    index=lexicon();seen={};owned=set(map(key_token,lex(anchor)))
    for j in range(len(keys)):
        for n in (3,2,1):
            phrase=tuple(keys[j:j+n])
            if len(phrase)!=n or phrase not in index or set(phrase)<=owned:continue
            label,slug=index[phrase]
            if not set(phrase)-COMMON or not terms(label):continue
            publisher_boost=5 if len(slug)>3 and slug in pagehost else 0
            score=publisher_boost+min(n,2)*2+int(n==1 and bool(re.search('[a-z][A-Z]',label)))
            seen[label]=max(seen.get(label,0),score)
    return sorted(seen.items(),key=lambda p:-p[1])[:4]
