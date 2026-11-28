"""Small public fixtures for the independent discovery gates."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import discovery
from guards import controls, product_identity, shop_scope_valid


class EvidenceTests(unittest.TestCase):
    def test_category_and_operating_system_are_not_an_identity(self):
        for label in ('Смарт-карта', 'Дополнительные модули', 'ОС Cirrus', 'OS Nimbus', 'Типовой компонент'):
            with self.subTest(label=label):
                self.assertFalse(product_identity(label))
        for label in ('Acme Reader', 'Acme Reader Layout', 'AB-1528X', 'Atlas Vault'):
            with self.subTest(label=label):
                self.assertTrue(product_identity(label))

    def test_do_not_join_adjacent_product_news(self):
        page = {
            'url': 'https://example.com/news', 'title': 'Новости',
            'paragraphs': ['Acme Reader поддерживает работу с графическими документами.',
                           'Atlas Vault совместим с новыми версиями серверной платформы.'],
        }
        with patch.object(discovery, 'mentions', return_value=[('Atlas Vault', 4)]):
            for passage in discovery.passages(page, 'Acme Reader', 'auto'):
                self.assertIn(passage['text'], page['paragraphs'])
                self.assertFalse(passage['labels'])
        self.assertFalse(controls('integration', 'Acme Reader', 'Acme Reader', 'Atlas Vault',
                                  'Acme Reader обновлён. Atlas Vault совместим с сервером.', 'auto'))
        self.assertFalse(controls('integration', 'Acme Reader', 'Acme Reader', 'Atlas Vault',
                                  'Acme Reader и Atlas Vault представлены на выставке, которая поддерживает отрасль.', 'auto'))

    def test_two_distinct_products_in_same_family_can_have_a_relationship(self):
        quote = 'Acme Reader Layout — это совместимый модуль для Acme Reader.'
        self.assertTrue(controls('module', 'Acme Reader', 'Acme Reader', 'Acme Reader Layout', quote, 'module'))
        self.assertFalse(controls('module', 'Acme Reader', 'Acme Reader', 'Acme Reader', quote, 'module'))
        self.assertTrue(controls('renew', 'Acme Reader', 'Acme Reader', 'Acme Reader',
                                 'Компания начала продление действующих лицензий Acme Reader.', 'renew'))

    def test_accept_backup_clause_and_reject_exclusive_qualification(self):
        quote = 'Atlas Vault поддерживает резервное копирование почты Acme Mail.'
        self.assertTrue(controls('backup', 'Acme Mail', 'Acme Mail', 'Atlas Vault', quote, 'backup'))
        original = quote[:-1] + '; локальные редакции несовместимы.'
        self.assertFalse(controls('backup', 'Acme Mail', 'Acme Mail', 'Atlas Vault', quote, 'backup', source_block=original))
        support = 'Система резервного копирования Atlas Vault поддерживает Acme Mail.'
        self.assertTrue(controls('backup', 'Acme Mail', 'Acme Mail', 'Atlas Vault', support, 'backup'))
        self.assertFalse(controls('backup', 'Atlas Vault', 'Atlas Vault', 'Acme Mail', support, 'backup'))

    def test_live_legal_terms_override_a_broad_audience_label(self):
        title = 'Atlas Vault, расширенная редакция'
        body = [title, 'Тип клиента: физлицо, юрлицо',
                'Доступно только юридическим лицам и ИП — не предназначено для личных целей.']
        self.assertFalse(shop_scope_valid('Acme Reader', 'B2C', title, '', 'integration', paragraphs=body))
        self.assertTrue(shop_scope_valid('Acme Reader', 'B2B', title, '', 'integration', paragraphs=body))
        self.assertTrue(shop_scope_valid('Acme Reader', 'B2C', title, '', 'integration', paragraphs=[
            title, 'Похожие товары', 'Доступно только юридическим лицам.']))

    def test_live_platform_scope_and_product_type(self):
        body = ['Atlas Vault', 'Операционная система Nimbus']
        self.assertFalse(shop_scope_valid('Acme Reader for Linux', 'B2B', 'Atlas Vault', '', 'integration', paragraphs=body))
        self.assertTrue(shop_scope_valid('Acme Reader for Linux', 'B2B', 'Atlas Vault for Linux', '', 'integration'))
        self.assertFalse(shop_scope_valid('Acme Signer', 'B2B', 'Atlas Key, смарт-карта', '', 'module'))


if __name__ == '__main__':
    unittest.main()
