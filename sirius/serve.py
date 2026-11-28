#!/usr/bin/env python3
"""Loopback API for the locally prepared Sirius ranker and web agent."""
from threading import Thread, Lock, Event
from urllib.parse import urlsplit
import argparse
import atexit
import json
import logging
import os
import secrets
import signal
import time

from benchmark.ranker import DEFAULT_WEEKS, purchase_age
from catalog import DB, products, rank_history, scoring_model
from discovery import discover, INTENTS
from model import LocalModel, MODEL, discover_path

LOG = logging.getLogger('sirius')
VERSION = '2.2'
MAX_REQUEST_BYTES = 128 * 1024

class Busy(Exception):
    pass


def purchase_request(req):
    listing = products()
    if 'history' in req:
        history = req['history']
        if 'sku' in req or not isinstance(history, list) or not history:
            raise ValueError('Нужен непустой список покупок.')
    else:
        history = [{'sku': req.get('sku'), 'weeks_ago': DEFAULT_WEEKS}]
    purchases = []
    for entry in history:
        if not isinstance(entry, dict) or not isinstance(entry.get('sku'), str) or entry['sku'] not in listing:
            raise ValueError('Покупка должна содержать SKU из списка.')
        purchases.append((entry['sku'], purchase_age(entry.get('weeks_ago'))))
    return tuple(purchases)


class Jobs:
    def __init__(self, model):
        self.model = model
        self.jobs = {}
        self.lock = Lock()

    def launch(self, product, segment, intent, units, owned=()):
        now = time.monotonic()
        with self.lock:
            self.jobs = {k: v for k, v in self.jobs.items() if v['created'] > now - 1800}
            active = [v for v in self.jobs.values() if v['status'] == 'running']
            if len(active) >= 2:
                raise Busy('Два поиска уже в работе. Дождитесь завершения или отмены предыдущего запроса.')
            finished = sorted((v['created'], k) for k,v in self.jobs.items() if v['status'] == 'finished')
            for _, k in finished[:max(0, len(self.jobs)-31)]:
                del self.jobs[k]
            uid = secrets.token_urlsafe(18)
            job = {'status':'running','trace':[],'result':None,'created':now,'cancel':Event()}
            self.jobs[uid] = job

        def check():
            if job['cancel'].is_set():
                raise RuntimeError('Поиск остановлен.')
            if time.monotonic() - now > 165:
                raise RuntimeError('Истекло время поиска. Уточните тему и повторите попытку.')

        def report(event):
            check()
            with self.lock:
                job['trace'].append(event)

        def ask(*args):
            check()
            return self.model.ask(*args)

        def run():
            try:
                kwargs = {'owned': owned} if owned else {}
                result = discover(product, segment, intent, ask, report, units, **kwargs)
            except Exception as exc:
                detail = str(exc)[:180] if isinstance(exc, RuntimeError) else 'Источник или модель недоступны. Повторите позднее.'
                result = {'status':'error','detail':detail,'cards':[]}
                LOG.warning("search_failed type=%s", type(exc).__name__)
            with self.lock:
                job['result'] = result
                job['status'] = 'finished'
            LOG.info("search_finished status=%s offers=%d elapsed=%.1f",result['status'],len(result['cards']),time.monotonic()-now)

        Thread(target=run, daemon=True).start()
        return uid

    def snapshot(self, uid):
        with self.lock:
            job = self.jobs.get(uid)
            if job is None:
                return None
            return {'status':job['status'],'trace':list(job['trace']),'result':job['result']}

    def cancel(self, uid):
        with self.lock:
            if uid in self.jobs:
                self.jobs[uid]['cancel'].set()

class App:
    def __init__(self, model, port, public_origin=None):
        self.model = model
        self.jobs = Jobs(model)
        self.port = port
        self.hosts = {f'localhost:{port}', f'127.0.0.1:{port}'}
        self.origins = {'http://'+h for h in self.hosts}
        if public_origin:
            parts = urlsplit(public_origin)
            if (parts.scheme != 'https' or not parts.hostname or parts.username is not None
                    or parts.password is not None or parts.path not in ('', '/')
                    or parts.query or parts.fragment or '*' in parts.netloc):
                raise ValueError('SIRIUS_PUBLIC_ORIGIN должен содержать один полный HTTPS-адрес стенда.')
            if parts.port is not None and not 1 <= parts.port <= 65535:
                raise ValueError('В адресе стенда указан недопустимый порт.')
            host = parts.netloc.lower()
            self.hosts.add(host)
            self.origins.add('https://' + host)
        self.listing = [{k:x[k] for k in ('sku','title','article','display','preferred','warm')} for x in products().values()]
        sn, _ = scoring_model()
        if sn.ids != [entry['sku'] for entry in self.listing if entry['warm']]:
            raise ValueError('Каталог и агрегаты Sirius собраны из разных наборов SKU.')

    def dispatch(self, env):
        method = env['REQUEST_METHOD']
        path = env['PATH_INFO']
        if env.get('HTTP_HOST','').lower() not in self.hosts:
            return 403, {'error':'Для этого адреса запросы не разрешены.'}
        if method=='GET':
            if path in ('/healthz','/readyz'):
                available=self.model.installed and len(self.listing)>0
                health = {'up': True, 'model_available': self.model.installed, 'products': len(self.listing)}
                if path == '/readyz':
                    health.update(model=getattr(self.model, 'label', MODEL), model_ready=self.model.ready())
                return (200 if path == '/healthz' or available else 503), health
            if path=='/api/status':
                return 200, {'version':2,'release':VERSION,'multiHistory':True,'model':getattr(self.model, 'label', MODEL),'live':self.model.installed,'total':len(self.listing),'warm':sum(v['warm'] for v in self.listing)}
            if path=='/api/products':
                return 200,self.listing
            if path.startswith('/api/jobs/'):
                result=self.jobs.snapshot(path.rsplit('/',1)[-1])
                return (200,result) if result else (404,{'error':'Этот поиск больше не доступен.'})
            return 404, {'error':'Не найдено'}
        if method!='POST':
            return 405,{'error':'Метод не поддерживается'}
        if env.get('HTTP_ORIGIN') and env['HTTP_ORIGIN'] not in self.origins:
            return 403, {'error':'Посторонний источник запроса'}
        if env.get('CONTENT_TYPE','').split(';')[0].strip()!='application/json':
            return 415, {'error':'Требуется JSON'}
        length=int(env.get('CONTENT_LENGTH') or 0)
        if not 0 < length <= MAX_REQUEST_BYTES:
            return 400, {'error':'Неверный размер запроса'}
        req=json.loads(env['wsgi.input'].read(length))
        if not isinstance(req,dict):
            return 400, {'error':'Неверный формат'}
        if path=='/api/cancel':
            self.jobs.cancel(str(req.get('id','')))
            return 200, {'ok':True}
        if path not in ('/api/sirius','/api/search'):
            return 404, {'error':'Не найдено'}
        segment=req.get('segment');intent=req.get('intent','auto');units=req.get('units','')
        if segment not in ('B2B','B2C') or not isinstance(intent,str) or intent not in INTENTS:
            return 400, {'error':'Выберите сегмент и направление из списка.'}
        try:
            purchases = purchase_request(req)
        except ValueError as exc:
            return 400, {'error': str(exc)}
        owned = {sku for sku, _ in purchases}
        anchor = req.get('search_sku', min(purchases, key=lambda item: (item[1], item[0]))[0])
        if not isinstance(anchor, str) or anchor not in owned:
            return 400, {'error':'Выберите товар для веб-поиска из истории клиента.'}
        if units not in ('','0','5','25'):
            return 400, {'error':'Неизвестное число почтовых ящиков.'}
        units=int(units) if intent=='backup' and units else None
        ranked=rank_history(purchases,segment)
        if path=='/api/sirius':
            return 200,ranked
        if ranked['cards']:
            return 409, {'error':'Sirius уже подобрал карточки. Внешний поиск пропущен.'}
        if not self.model.installed:
            return 503, {'error':'Подключите веса Qwen и llama-server по инструкции в sirius/README.md.'}
        listing = products()
        other_owned = tuple(listing[sku] for sku in sorted(owned - {anchor}))
        return 202, {'id':self.jobs.launch(listing[anchor],segment,intent,units,other_owned)}

    def __call__(self,environ,start_response):
        try:
            status,value=self.dispatch(environ)
        except Busy as e:
            status,value=429,{'error':str(e)}
        except (ValueError,TypeError,UnicodeError):
            status,value=400,{'error':'Некорректный JSON или параметры запроса.'}
        except Exception:
            LOG.exception('request_failed')
            status,value=500,{'error':'Внутренняя ошибка обработки.'}
        from http import HTTPStatus
        mime='application/json; charset=utf-8';body=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()
        start_response(f'{status} {HTTPStatus(status).phrase}',[('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('Content-Security-Policy',"default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; connect-src 'self'")])
        return [body]

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8765)
    p.add_argument('--model');p.add_argument('--llama-server')
    p.add_argument('--warm-model', action='store_true', help='Load the local model before opening the API.')
    args=p.parse_args()
    if not 1 <= args.port <= 65535:
        p.error('--port must be between 1 and 65535')
    if not DB.is_file():
        p.error('Подготовьте SQLite командой sirius/tools/prepare.py или задайте SIRIUS_CATALOG.')
    from waitress import create_server
    model=LocalModel(discover_path(args.llama_server,'SIRIUS_LLAMA_SERVER','llama-b12758/llama-server'),discover_path(args.model,'SIRIUS_GGUF','qwen2.5-1.5b-instruct-q4_k_m.gguf'))
    atexit.register(model.stop)
    app=App(model,args.port,os.getenv('SIRIUS_PUBLIC_ORIGIN'))
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    def exit_signal(signum,frame):raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,exit_signal)
    if args.warm_model:
        try:
            model.start()
        except KeyboardInterrupt:
            return
        except RuntimeError as exc:
            raise SystemExit(str(exc)) from None
    try:
        srv=create_server(app,host='127.0.0.1',port=args.port,threads=6,channel_timeout=45,connection_limit=64,max_request_body_size=MAX_REQUEST_BYTES,max_request_header_size=16384)
    except OSError as exc:
        raise SystemExit(f'Порт {args.port} недоступен. Выберите другой порт для движка и задайте SIRIUS_PORT студии. Причина: {exc}') from None
    print(f'http://127.0.0.1:{args.port}/api/status',flush=True)
    try:srv.run()
    except KeyboardInterrupt:pass
    finally:srv.close();model.stop()
if __name__=='__main__':main()
