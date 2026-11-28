"""Serve the supplied ZIP as a read-only preview without unpacking it."""

from dataclasses import dataclass
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import unquote
from zipfile import ZipFile

PREFIX = '/api/preview-archive/'
ASSET_TYPES = {
    '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp',
    '.avif': 'image/avif', '.svg': 'image/svg+xml', '.ico': 'image/x-icon',
    '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf',
}
CSP = (
    "default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "font-src 'self' data:; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'self'; sandbox allow-same-origin"
)


@dataclass(frozen=True)
class PreviewFile:
    data: bytes
    content_type: str


class StaticPage(HTMLParser):
    skip_tags = {'script', 'iframe', 'object', 'noscript', 'template'}
    forbidden_attrs = {'href', 'ping', 'target', 'action', 'formaction', 'formtarget'}

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.output = []
        self.skip = []
        self.title_parts = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.append(tag)
            return
        if tag in self.skip_tags:
            self.skip.append(tag)
            return
        attributes = dict(attrs)
        if tag in {'base', 'frame', 'embed'} or tag == 'meta' and 'http-equiv' in attributes:
            return
        if tag == 'input' and (attributes.get('type') or '').lower() in {'hidden', 'password'}:
            return
        if tag == 'link' and (attributes.get('rel') or '').lower() not in {'stylesheet', 'icon', 'shortcut icon'}:
            return
        if tag == 'title':
            self.in_title = True
        if tag in {'a', 'area', 'form', 'input', 'button'}:
            safe_attrs = [(name, value) for name, value in attrs if name not in self.forbidden_attrs]
            rendered = ''.join(f' {name}' if value is None else f' {name}="{escape(value, quote=True)}"'
                               for name, value in safe_attrs)
            self.output.append(f'<{tag}{rendered}>')
        else:
            self.output.append(self.get_starttag_text())

    def handle_startendtag(self, tag, attrs):
        if tag not in self.skip_tags:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag == 'title':
            self.in_title = False
        if tag not in self.skip_tags:
            self.output.append(f'</{tag}>')

    def handle_data(self, data):
        if not self.skip:
            self.output.append(data)
            if self.in_title:
                self.title_parts.append(data)

    def handle_entityref(self, name):
        self.handle_data(f'&{name};')

    def handle_charref(self, name):
        self.handle_data(f'&#{name};')

    def handle_decl(self, decl):
        if not self.skip:
            self.output.append(f'<!{decl}>')


class ArchivePreview:
    def __init__(self, path):
        self.files = {}
        with ZipFile(path) as archive:
            index = archive.getinfo('index.html')
            assets = []
            for name in archive.namelist():
                suffix = PurePosixPath(name).suffix.lower()
                if suffix in ASSET_TYPES and name == str(PurePosixPath(name)) and '..' not in name.split('/') and not name.startswith('/'):
                    assets.append((archive.getinfo(name), ASSET_TYPES[suffix]))
            if index.file_size + sum(asset.file_size for asset, _ in assets) > 32 * 1024 * 1024:
                raise ValueError('Страница и ресурсы архива превышают 32 МБ.')
            page = StaticPage()
            page.feed(archive.read(index).decode('utf-8-sig'))
            page.close()
            self.title = ' '.join(unescape(''.join(page.title_parts)).split())[:120] or 'Сохранённая страница'
            self.files['index.html'] = PreviewFile(''.join(page.output).encode(), 'text/html; charset=utf-8')
            for asset, media_type in assets:
                self.files[asset.filename] = PreviewFile(archive.read(asset), media_type)

    def lookup(self, path):
        return self.files.get(unquote(path.removeprefix(PREFIX)))
