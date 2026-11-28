"""Live organic web search and bounded, public-only HTTPS document reading."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit, urlunsplit, urlencode, urljoin, quote
import gzip, hashlib, io, ipaddress, re, socket, ssl, time
import zlib
from xml.etree import ElementTree

UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
CONTEXT=ssl.create_default_context()
def words(text):
    return re.findall(r'[a-zа-яё0-9]+',text.casefold().replace('ё','е'))
def clean(text):
    return ' '.join(text.split())
def host(url):
    return (urlsplit(url).hostname or '').casefold()
def https_url(url):
    p=urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username is not None or p.password is not None or p.port not in (None,443):
        raise ValueError('Нужен публичный HTTPS-адрес')
    if '.' not in p.hostname or p.hostname.endswith(('.localhost','.local','.internal','.test')):
        raise ValueError('Непубличный адрес')
    return p

class PublicConnection(HTTPSConnection):
    def connect(self):
        records=socket.getaddrinfo(self.host,443,type=socket.SOCK_STREAM)
        if not records or any(not ipaddress.ip_address(r[4][0]).is_global for r in records):
            raise ValueError('Непубличный адрес')
        # Connect to the already-validated address; TLS still validates the original hostname.
        record=next((r for r in records if r[0]==socket.AF_INET),records[0])
        plain=socket.socket(record[0],record[1],record[2])
        try:
            plain.settimeout(self.timeout)
            plain.connect(record[4])
            self.sock=self._context.wrap_socket(plain,server_hostname=self.host)
        except BaseException:
            plain.close()
            raise

def fetch(url,limit=2_700_000,timeout=7,allow_pdf=False,*,user_agent=UA,allow_url=None,allow_gzip=False):
    for _ in range(4):
        p=https_url(url)
        if allow_url is not None and not allow_url(url):
            raise ValueError('Адрес исключён политикой источника')
        conn=PublicConnection(p.hostname.encode('idna').decode(),timeout=timeout,context=CONTEXT)
        try:
            path=quote(p.path or '/',safe="/%:@!$&'()*+,;=-._~")
            conn.request('GET',path+('?' + p.query if p.query else ''),headers={'User-Agent':user_agent,'Accept-Language':'ru,en;q=0.7','Accept-Encoding':'identity','Accept':'text/html,application/rss+xml,application/xml,text/plain;q=.9,*/*;q=.1'})
            resp=conn.getresponse()
            if resp.status in (301,302,303,307,308):
                location=resp.getheader('Location')
                if not location:raise ValueError('Пустой редирект')
                url=urljoin(url,location);continue
            if resp.status!=200:raise ValueError(f'HTTP {resp.status}')
            content=resp.getheader('Content-Type','').lower()
            if allow_pdf and 'application/pdf' in content:
                raw=resp.read(limit+1)
                if len(raw)>limit:raise ValueError('PDF превышает лимит чтения')
                return raw,url
            compressed=allow_gzip and ('gzip' in content or p.path.endswith('.xml.gz') or resp.getheader('Content-Encoding')=='gzip')
            if not compressed and not any(x in content for x in ('html','text/','xml')):raise ValueError('Формат страницы не поддерживается')
            raw=resp.read(limit+1)
            if compressed and raw.startswith(b'\x1f\x8b'):
                try:
                    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
                        raw=stream.read(limit+1)
                except (EOFError, zlib.error) as exc:
                    raise ValueError('Сжатая карта превышает лимит или повреждена') from exc
            # A document can contain large scripts after its article; parse only a bounded prefix.
            match=re.search(rb'charset=["\x27]?([\w-]+)',raw[:5000],re.I)
            enc=resp.headers.get_content_charset() or (match.group(1).decode() if match else 'utf-8')
            return raw[:limit].decode(enc,errors='replace'),url
        finally:conn.close()
    raise ValueError('Слишком много редиректов')

class OrganicLinks(HTMLParser):
    def __init__(self):
        super().__init__();self.links=[];self.active=None;self.text=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='a':
            self.active=None
            if 'OrganicTitle-Link' in a.get('class','') and a.get('href','').startswith('https://'):
                self.active=a['href'];self.text=[]
    def handle_data(self,s):
        if self.active:self.text.append(s)
    def handle_endtag(self,tag):
        if self.active and tag=='a':
            self.links.append({'title':clean(' '.join(self.text)),'url':self.active});self.active=None

def search(query):
    errors=[]
    for provider,base in [('Яндекс','https://yandex.ru/search/?'+urlencode({'text':query})),('Bing RSS','https://www.bing.com/search?'+urlencode({'format':'rss','q':query}))]:
        try:
            text,_=fetch(base,limit=2_500_000,timeout=8)
            if provider=='Яндекс':
                parser=OrganicLinks();parser.feed(text);links=parser.links
            else:
                links=[{'title':n.findtext('title',''),'url':n.findtext('link','')} for n in ElementTree.fromstring(text).findall('.//item')]
            seen=set();hits=[]
            for row in links:
                u=row['url'].split('#')[0]
                try: https_url(u)
                except ValueError:continue
                domain=host(u)
                if domain in ('yabs.yandex.ru','yandex.ru','www.bing.com') or len(u)>1000 or u in seen:continue
                seen.add(u);hits.append(dict(title=row['title'][:220],url=u))
                if len(hits)==8:break
            if hits:return dict(query=query,engine=provider,results=hits,errors=errors)
            errors.append(provider+': нет органических результатов')
        except (OSError,HTTPException,ValueError,LookupError,ElementTree.ParseError) as exc:errors.append(provider+': '+str(exc)[:85])
    return dict(query=query,engine='',results=[],errors=errors)

class Article(HTMLParser):
    blocks={'p','div','h1','h2','h3','h4','li','tr','section','article','br','dt','dd'}
    ignore={'script','style','noscript','svg','header','footer','nav','form'}
    def __init__(self):
        super().__init__();self.lines=[];self.buf=[];self.skip=[];self.intitle=False;self.title='';self.inh1=False;self.heading=''
    def flush(self):
        val=clean(' '.join(self.buf));self.buf=[]
        if val:self.lines.append(val)
    def handle_starttag(self,t,a):
        if t in self.ignore:self.skip.append(t)
        if self.skip:return
        if t=='title':self.intitle=True
        if t=='h1':self.inh1=True
        if t in self.blocks:self.flush()
    def handle_endtag(self,t):
        if self.skip:
            if self.skip[-1]==t:self.skip.pop()
            return
        if t=='title':self.intitle=False
        if t=='h1':self.inh1=False
        if t in self.blocks:self.flush()
    def handle_data(self,d):
        if self.skip:return
        if self.inh1:self.heading+=d
        if self.intitle:self.title+=d
        else:self.buf.append(d)
    def paragraphs(self):
        self.flush()
        return list(dict.fromkeys(x for x in self.lines if len(x)>=12))
def read_page(row,**fetch_options):
    try:
        markup,url=fetch(row['url'],limit=4_500_000,allow_pdf=True,**fetch_options)
        if isinstance(markup,bytes):
            try:from pypdf import PdfReader
            except ImportError:raise ValueError('Для чтения PDF нужен pypdf')
            try:
                pdf=PdfReader(io.BytesIO(markup))
                lines=[]
                for i in range(min(12,len(pdf.pages))):
                    # Keep the text from the same page together for tables and wrapped lines.
                    for chunk in re.split(r'\n\s*\n|(?<=[.!?])\s+(?=[А-ЯA-Z])',pdf.pages[i].extract_text() or ''):
                        line=clean(chunk)
                        if len(line)>15:lines.extend(line[j:j+850] for j in range(0,min(10000,len(line)),850))
            except Exception:raise ValueError('Не удалось прочитать текст PDF')
            if not lines:raise ValueError('PDF без извлекаемого текста')
            return dict(url=url,title=row['title'],paragraphs=lines,hash=hashlib.sha256(markup).hexdigest())
        article=Article();article.feed(markup)
        ps=article.paragraphs()
        if len(' '.join(ps))<80:raise ValueError('Недостаточно текста')
        return dict(url=url,title=clean(article.title)[:200] or row['title'],paragraphs=ps,heading=clean(article.heading)[:225],hash=hashlib.sha256(markup.encode()).hexdigest())
    except (ValueError,OSError,HTTPException,LookupError) as ex:return dict(url=row['url'],title=row['title'],error=str(ex)[:120])
