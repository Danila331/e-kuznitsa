#!/usr/bin/env python3
"""Loopback HTTP server for the recommendation studio."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from urllib.parse import urlsplit
from zipfile import BadZipFile

import engine
from archive_preview import ArchivePreview, CSP, PREFIX, PreviewFile
from local_sirius import LocalSirius, UpstreamError, valid_job_id


def loopback_authority(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme in ('http', 'https') and parts.hostname in ('127.0.0.1', 'localhost', '::1')
                and parts.username is None and parts.password is None and not parts.path and not parts.query and not parts.fragment)
    except ValueError:
        return False


class Server(ThreadingHTTPServer):
    def __init__(self, port, local_sirius=False, preview=None):
        self.preview = preview
        self.adapter = LocalSirius() if local_sirius else None
        super().__init__(('127.0.0.1', port), Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, format, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {'error': 'Некорректный HTTP-запрос или недоступный метод.'}, head_only=self.command == 'HEAD')

    def reply(self, status, obj, *, head_only=False):
        archive_file = isinstance(obj, PreviewFile)
        data = obj.data if archive_file else json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()
        self.send_response(status)
        self.send_header('Content-Type', obj.content_type if archive_file else 'application/json; charset=utf-8')
        if archive_file:
            self.send_header('Content-Security-Policy', CSP)
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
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
        length = int(value) if value.isascii() and value.isdigit() and len(value) <= 5 else 0
        if not 0 < length <= 8192:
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
            if path == '/api/bootstrap':
                payload = adapter.bootstrap() if adapter else engine.bootstrap()
                if self.server.preview:
                    payload['previewArchive'] = {'title': self.server.preview.title, 'src': PREFIX + 'index.html'}
                return 200, payload
            if self.server.preview and path.startswith(PREFIX):
                asset = self.server.preview.lookup(path)
                if asset is not None:
                    return 200, asset
            if adapter and path.startswith('/api/jobs/'):
                key = path.removeprefix('/api/jobs/')
                if valid_job_id(key):
                    return 200, adapter.progress(key)
        if method == 'POST':
            if path == '/api/run':
                body = self.request_body()
                params = engine.parse_request(body)
                if adapter:
                    result = adapter.run(*params, mailboxes=body.get('mailboxes', ''))
                else:
                    result = engine.recommend(*params)
                return (202 if 'searchId' in result else 200), result
            if path == '/api/recommend':
                params = engine.parse_request(self.request_body())
                return 200, adapter.recommend(*params) if adapter else engine.recommend(*params)
            if adapter and path == '/api/search':
                body = self.request_body()
                params = engine.parse_request(body)
                return 202, adapter.search(*params, mailboxes=body.get('mailboxes', ''))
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
            if not loopback_authority(f'http://{host}') or (origin and not loopback_authority(origin)):
                status, obj = 403, {'error': 'Доступ разрешён только с локальной машины.'}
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
    parser.add_argument('--local-sirius', action='store_true', help='Connect to the separate private Sirius server on port 8765.')
    parser.add_argument('--preview-archive', help='Local ZIP with an index.html snapshot for the center pane.')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('--port must be between 1 and 65535')
    try:
        preview = ArchivePreview(args.preview_archive) if args.preview_archive else None
    except (OSError, KeyError, ValueError, BadZipFile) as exc:
        parser.error(f'Не удалось открыть ZIP предпросмотра: {exc}')
    with Server(args.port, args.local_sirius, preview) as server:
        mode = 'local-sirius' if args.local_sirius else 'synthetic'
        print(f'http://127.0.0.1:{args.port} ({mode})', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
