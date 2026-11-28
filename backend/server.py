#!/usr/bin/env python3
"""Loopback HTTP server for the recommendation studio."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from urllib.parse import urlsplit

import engine
from benchmark_report import report as benchmark_report
from local_sirius import LOCAL_HISTORY_LIMIT, LocalSirius, UpstreamError, upstream, valid_job_id


def loopback_authority(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme in ('http', 'https') and parts.hostname in ('127.0.0.1', 'localhost', '::1')
                and parts.username is None and parts.password is None and not parts.path and not parts.query and not parts.fragment)
    except ValueError:
        return False


def configured_origin(value):
    if not value:
        return None
    parsed = urlsplit(value)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.path not in ('', '/') or parsed.query
            or parsed.fragment or '*' in parsed.netloc):
        raise ValueError('STUDIO_PUBLIC_ORIGIN должен содержать один HTTPS-адрес без пути.')
    if parsed.port is not None and not 1 <= parsed.port <= 65535:
        raise ValueError('Некорректный порт стенда.')
    return 'https://' + parsed.netloc.lower()


def allowed_request(host, origin, public_origin):
    allowed_host = loopback_authority('http://' + host) or (
        public_origin is not None and 'https://' + host.lower() == public_origin)
    return allowed_host and (not origin or loopback_authority(origin) or origin == public_origin)


class Server(ThreadingHTTPServer):
    def __init__(self, port, local_sirius=False):
        self.public_origin = configured_origin(os.getenv('STUDIO_PUBLIC_ORIGIN'))
        self.public_readiness = os.getenv('STUDIO_PUBLIC_READINESS') == '1'
        self.adapter = LocalSirius() if local_sirius else None
        super().__init__(('127.0.0.1', port), Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, format, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {'error': 'Некорректный HTTP-запрос или недоступный метод.'}, head_only=self.command == 'HEAD')

    def reply(self, status, obj, *, head_only=False):
        data = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        if not head_only:
            self.wfile.write(data)

    def request_body(self):
        if self.headers.get_content_type() != 'application/json':
            raise UpstreamError(415, 'Требуется Content-Type application/json.')
        value = self.headers.get('Content-Length') or ''
        length = int(value) if value.isascii() and value.isdigit() and len(value) <= 6 else 0
        maximum = 128 * 1024 if self.server.adapter else 8192
        if not 0 < length <= maximum:
            raise ValueError('Неверный размер запроса.')
        try:
            return json.loads(self.rfile.read(length))
        except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
            raise ValueError('Некорректный JSON.') from exc

    def dispatch(self, method):
        path = self.path.partition('?')[0]
        adapter = self.server.adapter
        if method in ('GET', 'HEAD'):
            if path == '/healthz':
                return 200, {'ok': True, 'mode': 'local-sirius' if adapter else 'synthetic'}
            if path == '/api/health':
                if not adapter:
                    return 503, {'ok': False, 'mode': 'synthetic'}
                ready = upstream('/readyz')
                model = ready.get('model')
                products = ready.get('products')
                if not ready.get('model_ready') or not model or not products:
                    return 503, {'ok': False, 'mode': 'local-sirius'}
                if self.server.public_readiness and (products != 817 or model != 'Qwen2.5-1.5B-Instruct · Q4_K_M'):
                    return 503, {'ok': False, 'mode': 'local-sirius'}
                try:
                    benchmark_report()
                except (OSError, ValueError, KeyError, TypeError):
                    return 503, {'ok': False, 'mode': 'local-sirius'}
                return 200, {'ok': True, 'mode': 'local-sirius', 'model': model, 'products': products}
            if path == '/api/benchmark':
                try:
                    return 200, benchmark_report()
                except (OSError, ValueError, KeyError, TypeError):
                    return 503, {'error': 'Для просмотра метрик сформируйте локальный отчёт по инструкции Sirius.'}
            if path == '/api/bootstrap':
                return 200, adapter.bootstrap() if adapter else engine.bootstrap()
            if adapter and path.startswith('/api/jobs/'):
                key = path.removeprefix('/api/jobs/')
                if valid_job_id(key):
                    return 200, adapter.progress(key)
        if method == 'POST':
            if path == '/api/run':
                body = self.request_body()
                if adapter:
                    params = engine.parse_request(body, history_limit=LOCAL_HISTORY_LIMIT)
                    result = adapter.run(*params, mailboxes=body.get('mailboxes', ''), search_sku=body.get('search_sku'), history_ages=body.get('history_ages'))
                else:
                    result = engine.recommend(*engine.parse_request(body))
                return (202 if 'searchId' in result else 200), result
            if path == '/api/recommend':
                body = self.request_body()
                if adapter:
                    params = engine.parse_request(body, history_limit=LOCAL_HISTORY_LIMIT)
                    return 200, adapter.recommend(*params, search_sku=body.get('search_sku'), history_ages=body.get('history_ages'))
                return 200, engine.recommend(*engine.parse_request(body))
            if adapter and path == '/api/search':
                body = self.request_body()
                params = engine.parse_request(body, history_limit=LOCAL_HISTORY_LIMIT)
                return 202, adapter.search(*params, mailboxes=body.get('mailboxes', ''), search_sku=body.get('search_sku'), history_ages=body.get('history_ages'))
            if adapter and path == '/api/cancel':
                obj = self.request_body()
                key = obj.get('id') if isinstance(obj, dict) else None
                if not valid_job_id(key):
                    raise ValueError('Укажите корректный номер поиска.')
                return 200, adapter.cancel(key)
        return 404, {'error': 'Маршрут не найден.'}

    def handle_route(self, method):
        try:
            origin = self.headers.get('Origin')
            host = self.headers.get('Host', '')
            if self.server.public_readiness:
                host = self.headers.get('X-Forwarded-Host') or host
            railway_probe = (self.server.public_readiness and host.lower() == 'healthcheck.railway.app'
                             and not origin and method in ('GET', 'HEAD')
                             and self.path.partition('?')[0] == '/api/health')
            if not railway_probe and not allowed_request(host, origin, self.server.public_origin):
                status, obj = 403, {'error': 'Адрес запроса не разрешён для этой студии.'}
            else:
                status, obj = self.dispatch(method)
        except UpstreamError as exc:
            status, obj = exc.status, {'error': str(exc)}
        except ValueError as exc:
            status, obj = 400, {'error': str(exc)}
        except TimeoutError:
            status, obj = 408, {'error': 'Истекло время чтения запроса.'}
        except Exception:
            logging.exception('Studio request failed')
            status, obj = 500, {'error': 'Внутренняя ошибка обработки.'}
        try:
            self.reply(status, obj, head_only=method == 'HEAD')
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass

    def do_GET(self):
        self.handle_route('GET')

    def do_HEAD(self):
        self.handle_route('HEAD')

    def do_POST(self):
        self.handle_route('POST')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8772)
    parser.add_argument('--local-sirius', action='store_true', help='Connect to Sirius on loopback (SIRIUS_PORT, default 8765).')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('--port must be between 1 and 65535')
    with Server(args.port, args.local_sirius) as server:
        mode = 'local-sirius' if args.local_sirius else 'synthetic'
        print(f'http://127.0.0.1:{args.port} ({mode})', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
