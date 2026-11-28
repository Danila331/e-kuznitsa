"""Exercise the independently indexed fallback and its refusal path."""
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import discovery
import vendor_search as vendor


class CatalogTests(unittest.TestCase):
    def test_robot_policy_longest_and_specific_group(self):
        policy = vendor.robots_parse('''
            User-agent: *
            Disallow: /
            User-agent: SiriusCatalogBot
            Disallow: /docs/*/internal
            Allow: /docs/public/internal$
            Sitemap: https://example.com/sitemap.xml
        ''')
        self.assertTrue(policy.allows('https://example.com/'))
        self.assertTrue(policy.allows('https://example.com/docs/public/internal'))
        self.assertFalse(policy.allows('https://example.com/docs/public/internal/next'))
        self.assertFalse(policy.allows('https://example.com/docs/project/internal'))
        self.assertEqual(policy.maps, ('https://example.com/sitemap.xml',))

    def test_follows_public_map_and_deduplicates_scoped_results(self):
        site = ('example.com',)
        base = f'https://{site[0]}'
        pages = {
            '/robots.txt': 'User-agent: *\nDisallow: /private\nSitemap: '+base+'/sitemap.xml',
            '/sitemap.xml': f'''<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
                <sitemap><loc>{base}/part.xml</loc></sitemap>
                <sitemap><loc>{base}/part.xml</loc></sitemap>
                <sitemap><loc>https://other.example/map.xml</loc></sitemap></sitemapindex>''',
            '/part.xml': f'''<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
                <url><loc>{base}/support/acme-mail/</loc></url>
                <url><loc>{base}/support/acme-mail</loc></url>
                <url><loc>{base}/private/acme-mail</loc></url>
                <url><loc>https://other.example/acme-mail</loc></url>
                <url><loc>http://example.com/acme-mail</loc></url></urlset>''',
        }
        requested = []

        def fetch(url, *, allow_url, **_):
            self.assertTrue(allow_url(url))
            requested.append(url.removeprefix(base))
            return pages[requested[-1]], url

        with patch.object(vendor, 'fetch', fetch):
            index = vendor.collect(site, time.monotonic() + 5)
        self.assertEqual(requested, list(pages))
        hits = vendor.rank(index.entries, 'Acme Mail', ['резервное копирование Acme Mail'], 10)
        self.assertEqual([row['url'] for row in hits], [base+'/support/acme-mail/'])
        self.assertFalse(vendor.rank(index.entries, 'Atlas Writer', ['совместимые продукты'], 10))

    def test_discards_partial_map_data_on_explicit_access_refusal(self):
        site = ('example.com',)
        base = f'https://{site[0]}'
        called = []

        def fetch(url, **_):
            called.append(url)
            if url.endswith('/robots.txt'):
                paths = ('one.xml', 'blocked.xml', 'next.xml')
                return '\n'.join(f'Sitemap: {base}/{p}' for p in paths), url
            if url.endswith('/one.xml'):
                return f'<urlset><url><loc>{base}/support/acme-mail</loc></url></urlset>', url
            raise ValueError('HTTP 403')

        with patch.object(vendor, 'fetch', fetch):
            index = vendor.collect(site, time.monotonic() + 5)
        self.assertFalse(index.entries)
        self.assertIn('HTTP 403', index.errors[0])
        self.assertNotIn(base+'/next.xml', called)


class DiscoveryTests(unittest.TestCase):
    def test_empty_serp_with_blocked_live_page_yields_no_card(self):
        p = dict(display='Acme Mail', title='Acme Mail', sku='buy', mapped=None, article=None)
        result_row = dict(url='https://cyberprotect.ru/support/acme-mail', title='acme mail')
        serp = dict(engine='', results=[], errors=['Нет результатов'])
        fallback = dict(engine=vendor.ENGINE, results=[result_row], indexed=2, sources=[],
                        errors=['example.com/robots.txt: HTTP 403'])
        with patch.object(discovery, 'form_queries', return_value=('Acme Mail', ['Acme Mail backup'])), \
             patch.object(discovery, 'search', return_value=serp), \
             patch.object(discovery, 'search_vendor_pages', return_value=fallback) as search, \
             patch.object(discovery, 'read_vendor_page', return_value=dict(result_row, error='HTTP 403')) as read:
            result = discovery.discover(p, 'B2B', 'backup', self.fail, lambda _: None, 5)
        search.assert_called_once_with('Acme Mail', ['Acme Mail backup'])
        read.assert_called_once_with(result_row)
        self.assertEqual(result['status'], 'unavailable')
        self.assertEqual(result['cards'], [])
        self.assertIn('HTTP 403', [row['text'] for row in result['trace']])


if __name__ == '__main__':
    unittest.main()
