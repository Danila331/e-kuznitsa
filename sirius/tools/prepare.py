"""Build the SQLite serving data from the organizer's workbook and unchanged public YML."""
from pathlib import Path
from collections import Counter, defaultdict
from contextlib import closing
from io import BytesIO
from urllib.parse import urlsplit, unquote
from xml.etree import ElementTree as ET
import argparse, gzip, hashlib, json, os, sqlite3, sys, tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'benchmark'))
sys.path.insert(0, str(ROOT))
from catalog import install_lexicon
from serving import VERSION, save_serving_snapshot
from sirius import CUTOFF, load_input, snapshot

def normalized(s):
    return ''.join(c for c in (s or '').upper() if c.isalnum())

def public_display(title):
    label = title.casefold()
    # «Выгодный» is a documented VK WorkSpace tariff, even if the SKU title omits WorkSpace.
    # https://biz.mail.ru/docs/saas/ru/tariffs/info
    if ('коммуникационная платформа для бизнеса от vk workspace' in label
            or (label.startswith('vk тариф ') and 'выгодный' in label)):
        return 'VK WorkSpace'
    return title


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('workbook',type=Path)
    ap.add_argument('feed',type=Path)
    ap.add_argument('--output',type=Path,default=ROOT/'data/catalog.sqlite3')
    args = ap.parse_args()
    for source in (args.workbook, args.feed):
        if (args.output.resolve()==source.resolve() or
                (args.output.exists() and source.exists() and args.output.samefile(source))):
            ap.error('--output must differ from the workbook and feed paths.')
    with args.feed.open('rb') as stream:
        feed_sha256 = hashlib.file_digest(stream, 'sha256').hexdigest()
    rows,profiles = load_input(args.workbook)
    sn=snapshot(rows,profiles)
    trained = sn.n
    # Future rows supply product identity for the four selectable cold items only.
    # They never vote for the default customer segment or revise a trained item.
    meta = {}
    counts = defaultdict(Counter)
    for row in rows:
        sku = row[3]
        if row[2] <= CUTOFF:
            meta[sku] = row
            counts[sku][profiles[row[1]][0]] += 1
        elif sku not in sn.idx:
            meta.setdefault(sku, row)
    by_code, by_name = defaultdict(set), defaultdict(set)
    for sku, row in meta.items():
        article, title = row[4:6]
        if article:
            by_code[normalized(article)].add(sku)
        else:
            by_name[normalized(title)].add(sku)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as td:
        fresh=Path(td)/'build.sqlite3'
        with closing(sqlite3.connect(fresh)) as db, db:
            db.executescript(f'''
            create table product(sku text primary key,title text,article text,display text,preferred text,warm int,family text,buyers int,invoice int,mapped text);
            create table offer(id text primary key,sku text,name text,url text,audience text,grp text,available int,descr text);
            create virtual table search using fts5(name,sku,tokenize='unicode61');
            create table ranking_snapshot(version integer primary key check(version={VERSION}),aggregate blob not null);
            ''')
            with BytesIO() as aggregate:
                save_serving_snapshot(sn, aggregate)
                ranking_bytes = aggregate.tell()
                db.execute('insert into ranking_snapshot values(?,?)', (VERSION,aggregate.getbuffer()))
            matched=defaultdict(set)
            feed_file = gzip.open(args.feed, 'rb') if args.feed.suffix.lower() == '.gz' else args.feed.open('rb')
            with feed_file as fin:
                for _,o in ET.iterparse(fin,events=('end',)):
                    if o.tag!='offer':continue
                    oid=o.get('id');code=o.findtext('vendorCode') or '';url=o.findtext('url') or '';name=o.findtext('name') or ''
                    slug=unquote(urlsplit(url).path.rstrip('/').split('/')[-1])
                    alias=slug[:-len(oid)-1] if slug.endswith('-'+oid) else ''
                    links=by_code.get(normalized(alias),set())|by_code.get(normalized(code),set())
                    for sku in links or by_name.get(normalized(name),set()):matched[sku].add(oid)
                    if o.get('available')=='true':
                        audience=','.join(p.text for p in o.findall('param') if p.get('name')=='Пользователь' and p.text)
                        cursor=db.execute('insert into offer values(?,?,?,?,?,?,?,?)',(oid,code,name,url,audience,o.get('group_id'),1,o.findtext('description') or ''))
                        db.execute('insert into search(rowid,name,sku) values(?,?,?)',(cursor.lastrowid,name,code))
                    o.clear()
            for sku,row in meta.items():
                j=sn.idx.get(sku);title=sn.info[sku][0] if j is not None else row[5]
                display=public_display(title)
                mapped=next(iter(matched[sku])) if len(matched[sku])==1 else None
                if counts[sku]:
                    preferred = counts[sku].most_common(1)[0][0]
                else:
                    offer = db.execute('select audience from offer where id=?', (mapped,)).fetchone()
                    preferred = 'B2C' if offer and set(offer[0].split(',')) == {'Физлицо'} else 'B2B'
                db.execute('insert into product values(?,?,?,?,?,?,?,?,?,?)',(sku,title,row[4] or '',display,preferred,j is not None,sn.info[sku][1] if j is not None else row[6],int(sn.pop[j]) if j is not None else 0,int(sn.time_stages[j]) if j is not None else 0,mapped))
            del sn
            lexicon_entries = install_lexicon(db)
            count=db.execute('select count(*) from offer').fetchone()[0]
        os.replace(fresh,args.output)
    print(json.dumps({'selectable':len(meta),'trained':trained,'available_offers':count,'ranking_bytes':ranking_bytes,
                      'lexicon_entries':lexicon_entries,'feed_sha256':feed_sha256}))
if __name__=='__main__':main()
