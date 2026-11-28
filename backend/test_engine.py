import unittest
from unittest.mock import patch

import engine
from local_sirius import LocalSirius, UpstreamError


class DemoTests(unittest.TestCase):
    def test_default_sirius_graph(self):
        result = engine.recommend('b2b', ['meridian-mail'], 'sirius', 3, 'auto')
        self.assertEqual(result['status'], 'found')
        self.assertEqual([item['id'] for item in result['items']], ['meridian-backup', 'meridian-guard', 'meridian-vault'])
        self.assertTrue(all(item['anchorName'] == 'Меридиан Почта' and 'синтетического' in item['sourceName'] for item in result['items']))

    def test_filters_and_empty_result(self):
        result = engine.recommend('b2b', ['meridian-mail', 'meridian-backup'], 'sirius', 3, 'backup')
        self.assertEqual(result['status'], 'empty')
        self.assertEqual(engine.recommend('b2c', ['meridian-mail'], 'sirius', 3, 'auto')['items'], [])
        self.assertEqual(engine.recommend('b2b', ['coupon'], 'sirius', 3, 'auto')['items'], [])
        self.assertEqual(engine.recommend('b2c', [], 'sirius', 3, 'auto')['items'], [])

    def test_baseline_scores_and_ties(self):
        co = engine.recommend('b2c', ['office-home'], 'copurchase', 3, 'auto')['items']
        self.assertEqual([item['id'] for item in co], ['home-guard', 'office-pdf', 'home-backup'])
        self.assertTrue(all('Совместная покупка' == item['relation'] for item in co))
        popular = engine.recommend('b2c', [], 'popularity', 1, 'auto')['items']
        self.assertEqual([item['id'] for item in popular], ['office-home'])

    def test_request_validation(self):
        request = {'audience': 'b2b', 'history': ['coupon', 'coupon'], 'algorithm': 'sirius', 'limit': 3}
        self.assertEqual(engine.parse_request(request), ('b2b', ('coupon',), 'sirius', 3, 'auto'))
        for bad in ({'limit': True}, {'limit': 4}, {'history': [12]}, {'topic': []}, {'audience': 'all'}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                engine.parse_request({**request, **bad})


class PrivateAdapterTests(unittest.TestCase):
    listing = [{'sku': 'DEMO-A', 'title': 'Demo product', 'article': 'A', 'display': 'Demo', 'preferred': 'B2B', 'warm': True}]

    @patch('local_sirius.upstream')
    def test_purchase_ages_reach_ranking_and_search(self, fake):
        listing = self.listing + [{**self.listing[0], 'sku': 'DEMO-B', 'display': 'Second'}]
        fake.return_value = listing
        adapter = LocalSirius()
        query, anchor = adapter.prepare('b2b', ['DEMO-A','DEMO-B'], 'sirius', 'auto',
                                        history_ages={'DEMO-A': 44, 'DEMO-B': 0})
        self.assertEqual(query['history'], [{'sku':'DEMO-A','weeks_ago':44}, {'sku':'DEMO-B','weeks_ago':0}])
        self.assertEqual((query['search_sku'], anchor), ('DEMO-B','Second'))
        one, _ = adapter.prepare('b2b',['DEMO-A'],'sirius','auto',history_ages={'DEMO-A':2})
        self.assertEqual(one['history'],[{'sku':'DEMO-A','weeks_ago':2}])
        legacy, _ = adapter.prepare('b2b',['DEMO-A'],'sirius','auto')
        self.assertEqual(legacy['sku'],'DEMO-A')
        for bad in ({'OTHER':0}, {'DEMO-A':None}, {'DEMO-A':True}, {'DEMO-A':-1}, {'DEMO-A':1.5}):
            with self.assertRaises(ValueError):
                adapter.prepare('b2b',['DEMO-A'],'sirius','auto',history_ages=bad)

    @patch('local_sirius.upstream')
    def test_run_starts_search_only_when_no_cards(self, fake):
        empty = {'known': False, 'cards': []}
        card = {'id': 'part', 'name': 'Related product', 'url': 'https://example.com/offer'}
        adapter = LocalSirius()
        fake.side_effect = [self.listing, {'known': True, 'count': 1, 'related': 1, 'cards': [card]}]
        result = adapter.run('b2b', ['DEMO-A'], 'sirius', 3, 'backup', mailboxes='5')
        self.assertEqual([item['id'] for item in result['items']], ['part'])
        self.assertNotIn('searchId', result)
        self.assertEqual(fake.call_count, 2)
        key = 'job_test_1234567890'
        fake.side_effect = [self.listing, empty, self.listing, {'id': key}]
        result = adapter.run('b2b', ['DEMO-A'], 'sirius', 3, 'backup', mailboxes='5')
        self.assertEqual(result['searchId'], key)
        fake.assert_called_with('/api/search', {'sku': 'DEMO-A', 'segment': 'B2B', 'intent': 'backup', 'units': '5'})

    @patch('local_sirius.upstream')
    def test_run_represents_unavailable_web_search_as_error(self, fake):
        fake.side_effect = [self.listing, {'known': False, 'cards': []}, self.listing,
                            UpstreamError(503, 'Модель недоступна.')]
        result = LocalSirius().run('b2b', ['DEMO-A'], 'sirius', 3, 'auto')
        self.assertEqual(result['status'], 'error')
        self.assertEqual(result['detail'], 'Модель недоступна.')
        self.assertNotIn('searchId', result)

    @patch('local_sirius.upstream')
    def test_combined_history_keeps_protocol_ranking_separate_from_cards(self, fake):
        listing = [*self.listing, {**self.listing[0], 'sku': 'DEMO-B', 'display': 'Second'}]
        payload = {'segment': 'B2B', 'intent': 'auto', 'search_sku': 'DEMO-B',
                   'history': [{'sku': value, 'weeks_ago': 26} for value in ('DEMO-A', 'DEMO-B')]}
        protocol = [{'item_id': value, 'title': value} for value in ('first', 'second', 'third')]
        result_data = {'known': True, 'count': 3, 'related': 1, 'cards': [{'id': 'third', 'name': 'Third'}],
                       'protocol_top3': protocol}
        fake.side_effect = [listing, result_data]
        result = LocalSirius().run('b2b', ['DEMO-A', 'DEMO-B'], 'sirius', 1, 'auto', search_sku='DEMO-B')
        fake.assert_called_with('/api/sirius', payload)
        self.assertEqual(fake.call_count, 2)
        self.assertEqual(result['items'][0]['anchorName'], 'История покупок')
        self.assertEqual(result['protocolTop3'], protocol)

    @patch('local_sirius.upstream')
    def test_fallback_uses_selected_anchor_and_every_owned_sku(self, fake):
        listing = [*self.listing, {**self.listing[0], 'sku': 'DEMO-B', 'display': 'Second', 'warm': False}]
        key = 'job_test_1234567890'
        result_data = {'known': True, 'count': 1, 'related': 0, 'cards': [], 'protocol_top3': []}
        fake.side_effect = [listing, result_data, listing, {'id': key}]
        adapter = LocalSirius()
        result = adapter.run('b2b', ['DEMO-A', 'DEMO-B'], 'sirius', 3, 'backup', mailboxes='5', search_sku='DEMO-B')
        self.assertEqual(result['searchId'], key)
        _, scoring = fake.call_args_list[1].args
        self.assertEqual(fake.call_args.args, ('/api/search', {**scoring, 'units': '5'}))
        self.assertEqual(scoring['search_sku'], 'DEMO-B')
        self.assertEqual([purchase['sku'] for purchase in scoring['history']], ['DEMO-A', 'DEMO-B'])
        self.assertEqual(adapter.job(key).anchor, 'Second')
        fake.side_effect = [listing]
        with self.assertRaisesRegex(ValueError, 'из истории'):
            adapter.prepare('b2b', ['DEMO-A'], 'sirius', 'auto', search_sku='DEMO-B')

    @patch('local_sirius.upstream')
    def test_snapshot_does_not_claim_compatibility(self, fake):
        fake.side_effect = [self.listing, {'known': True, 'count': 42, 'related': 3, 'cards': [
            {'id': 'demo-b', 'name': 'Related product', 'url': 'https://example.com/offer', 'explanation': 'Похожее название'},
        ]}]
        result = LocalSirius().recommend('b2b', ['DEMO-A'], 'sirius', 3, 'backup')
        self.assertEqual(result['items'][0]['relation'], 'Сигнал Sirius')
        self.assertNotIn('sourceUrl', result['items'][0])
        self.assertTrue(any('только при дополнительном веб-поиске' in event for event in result['trace']))
        fake.assert_called_with('/api/sirius', {'sku': 'DEMO-A', 'segment': 'B2B', 'intent': 'backup'})

    @patch('local_sirius.upstream')
    def test_live_response_limit_and_provenance(self, fake):
        key = 'job_test_1234567890'
        source = {'id': 1, 'name': 'Found product', 'condition': 'Условие', 'quote': 'Цитата', 'source': 'https://example.com/evidence', 'url': 'javascript:unsafe', 'relation': 'backup'}
        events = [{'kind': 'verified', 'text': 'Found product'}]
        fake.side_effect = [self.listing, {'id': key}, {'status': 'running', 'trace': [], 'result': None},
                            {'status': 'finished', 'trace': events, 'result': {'status': 'ok', 'cards': [source, {**source, 'id': 2}]}}]
        adapter = LocalSirius()
        self.assertEqual(adapter.search('b2b', ['DEMO-A'], 'sirius', 1, 'backup', mailboxes='5'), {'id': key})
        fake.assert_called_with('/api/search', {'sku': 'DEMO-A', 'segment': 'B2B', 'intent': 'backup', 'units': '5'})
        with self.assertRaises(ValueError):
            adapter.search('b2b', ['DEMO-A'], 'sirius', 1, 'backup', mailboxes='50')
        self.assertEqual(adapter.progress(key)['status'], 'running')
        result = adapter.progress(key)['result']
        self.assertEqual(result['status'], 'found')
        self.assertEqual(len(result['items']), 1)
        self.assertEqual(result['items'][0]['sourceUrl'], 'https://example.com/evidence')
        self.assertEqual(result['items'][0]['evidence'], 'Цитата')
        self.assertNotIn('productUrl', result['items'][0])
        with self.assertRaises(UpstreamError):
            adapter.progress('unknown_job_123456')


if __name__ == '__main__':
    unittest.main()
