import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import pandas as pd
import requests
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'live_data'))

from live_data import update, publication_check


class RecoveryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.week = date(2026, 12, 27)
        for folder in ('resources', 'content'):
            (self.root/'asking'/folder).mkdir(parents=True)
        self.catalog = pd.DataFrame([dict(dataset_id='d', resource_id='r', date='2026-12-26',
                                          url='https://example.org/file?secret=hidden')])
        self.catalog.to_parquet(self.root/'asking/catalog.parquet')
        self.ledger = self.root/'asking/resources/seed.parquet'
        pd.DataFrame([dict(dataset_id='d', resource_id='r', date='2026-12-26', sha256='old',
                           status='failed', source_rows=0, warsaw_rows=0, attempt=3)]).to_parquet(self.ledger)
        self.prices = self.root/'asking/content/seed.parquet'
        pd.DataFrame([dict(dataset_id='d', source_sha256='old')]).to_parquet(self.prices)
        health = {key: dict(status='checked', last_success='2026-12-28')
                  for key in ('catalog', 'offer_batch', 'rcn_archive', 'rcn_wfs')}
        (self.root/'source_health.json').write_text(json.dumps(health))
        update.record_catalog_checks(self.root, date(2026, 12, 21), date(2026, 12, 28))

    def test_changed_catalog_restarts_day_without_mixing_pages(self):
        def page(count, key):
            return json.dumps({'meta': {'count': count}, 'data': [{'id': key}]})
        with mock.patch.object(update, 'get', side_effect=[page(2, 1), page(1, 2), page(1, 4)]), mock.patch.object(update.time, 'sleep'):
            result = update.catalog_day_pages(self.week)
        self.assertEqual(result, [json.loads(page(1, 4))])

    def test_growth_requires_matching_final_count_and_first_page(self):
        def page(count, key):
            return json.dumps({'meta': {'count': count}, 'data': [{'id': key}]})
        responses = [page(2, 1), page(3, 2), page(3, 3), page(3, 1)]
        with mock.patch.object(update, 'get', side_effect=responses), mock.patch.object(update.time, 'sleep'):
            self.assertEqual(len(update.scan_catalog_day(self.week)), 3)
        responses[-1] = page(4, 1)
        with mock.patch.object(update, 'get', side_effect=responses), mock.patch.object(update.time, 'sleep'):
            with self.assertRaisesRegex(RuntimeError, 'still changing'):
                update.scan_catalog_day(self.week)

    def test_retry_after_exhaustion_and_sanitized_reason(self):
        response = requests.Response()
        response.status_code = 403
        with mock.patch.object(update, 'get', side_effect=requests.HTTPError('hidden', response=response)) as get:
            self.assertFalse(update.process_batch(self.root, self.catalog, 500, '20261228000000'))
            self.assertFalse(update.process_batch(self.root, self.catalog, 500, '20261228120000'))
            self.assertEqual(get.call_count, 1)
        log = json.loads((self.root/'asking/errors/20261228000000.json').read_text())
        self.assertEqual(log[0]['reason'], 'url: HTTP 403')
        with mock.patch.object(update, 'get', return_value=b'Identyfikator lokalu,Miasto,Cena lokalu,Cena 1 m2\nA1,Warszawa,3842520,41000\n'):
            self.assertFalse(update.process_batch(self.root, self.catalog, 500, '20261229000000'))
        saved = pd.read_parquet(self.root/'asking/resources/20261229000000.parquet')
        self.assertEqual(saved.iloc[0].status, 'parsed')
        self.assertEqual(saved.iloc[0].attempt, 5)

    def test_publication_requires_ledger_content_and_completed_scans(self):
        self.assertTrue(publication_check.check(self.root, self.week))
        ledger = pd.read_parquet(self.ledger)
        ledger.loc[0, 'status'] = 'parsed'
        ledger.loc[0, 'warsaw_rows'] = 1
        ledger.to_parquet(self.ledger)
        self.assertEqual(publication_check.check(self.root, self.week), [])
        ledger.loc[0, 'sha256'] = 'missing'
        ledger.to_parquet(self.ledger)
        self.assertTrue(publication_check.check(self.root, self.week))
        (self.root/'asking/catalog_checks.json').unlink()
        self.assertTrue(any('scan' in item for item in publication_check.check(self.root, self.week)))
