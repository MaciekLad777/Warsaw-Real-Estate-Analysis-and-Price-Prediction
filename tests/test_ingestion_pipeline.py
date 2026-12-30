import json
import os
import tarfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import sys
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'live_data'))
from live_data import update
import wfs_rcn
import ovh_rcn

class IngestionPipelineTests(TestCase):
    def test_csv_delimiter_ignores_punctuation_in_description(self):
        body = ('Identyfikator lokalu,Miasto,Cena lokalu,Cena 1 m2,Opis\n'
                'A1,Warszawa,"3842520,00","41000,00","a;b;c;d;e;f;g;h"\n').encode()
        frame, = update.read(body)
        rows, _ = update.normalize(frame, dict(dataset_id='1', resource_id='2', date='2026-12-20', sha256='x'))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['price_pln'], 3842520)
        self.assertEqual(rows[0]['price_per_m2'], 41000)

    def test_relay_is_limited_to_catalog_and_city_archive(self):
        client = mock.Mock()
        client.get.return_value.content = b'data'
        with mock.patch.dict(os.environ, {'DANE_GOV_RELAY_URL': 'https://catalog.example', 'DANE_GOV_RELAY_TOKEN': 'test-token'}), mock.patch.object(update.LOCAL, 'session', client, create=True):
            self.assertEqual(update.get('https://api.dane.gov.pl/resources?page=2'), b'data')
            client.get.assert_called_once_with('https://catalog.example/resources?page=2', headers={'Authorization': 'Bearer test-token'}, timeout=(15, 60))
            target, options = update.source_target(update.RCN_PAGE)
            self.assertEqual(target, 'https://catalog.example/udostepniane-dane-rcn1')
            self.assertEqual(options['headers']['Authorization'], 'Bearer test-token')
            client.get.reset_mock()
            self.assertEqual(update.get('https://wms2.um.warszawa.pl/geoserver/rcn/wfs'), b'data')
            client.get.assert_called_once_with('https://wms2.um.warszawa.pl/geoserver/rcn/wfs', timeout=(15, 45))

    def test_ovh_checkpoint_import_and_stale_rejection(self):
        now = datetime(2026, 12, 23, 12, tzinfo=timezone.utc)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkpoint = root/'checkpoint'
            checkpoint.mkdir()
            version = '2026-12-21T15:44:08+00:00'
            pd.DataFrame({'source_key': ['a'], 'source_version': [version]}).to_parquet(checkpoint/'changes.parquet')
            (checkpoint/'manifest.json').write_text(json.dumps({'stored_changes': 1, 'latest_source_version': version}))
            health = {'status': 'checked', 'last_attempt': now.isoformat(), 'last_success': now.isoformat(), 'sha256': {name: ovh_rcn.digest(checkpoint/name) for name in ovh_rcn.FILES}}
            export = root/'export.tar.gz'
            def pack():
                (checkpoint/'health.json').write_text(json.dumps(health))
                with tarfile.open(export, 'w:gz') as archive:
                    for name in (*ovh_rcn.FILES, 'health.json'):
                        archive.add(checkpoint/name, arcname=name)
            pack()
            target = root/'data'
            result = ovh_rcn.import_checkpoint(target, export, now=now)
            self.assertEqual(result['status'], 'checked')
            path = target/'rcn/wfs/changes.parquet'
            before = path.read_bytes()
            health['last_attempt'] = (now-timedelta(hours=31)).isoformat()
            pack()
            with self.assertRaisesRegex(RuntimeError, 'failed or stale'):
                ovh_rcn.import_checkpoint(target, export, now=now)
            self.assertEqual(path.read_bytes(), before)
            health['last_attempt'] = now.isoformat()
            health['sha256']['changes.parquet'] = 'wrong'
            pack()
            with self.assertRaisesRegex(RuntimeError, 'checksum mismatch'):
                ovh_rcn.import_checkpoint(target, export, now=now)
            self.assertEqual(path.read_bytes(), before)

    def test_recent_catalog_continues_after_missing_next_link(self):
        def response(url):
            from urllib.parse import urlsplit, parse_qs
            query = parse_qs(urlsplit(url).query)
            number = int(query['page'][0])
            return json.dumps({'meta': {'count': 201}, 'links': {'next': None}, 'data': [{'id': str(i)} for i in range((number-1)*100, min(number*100, 201))]})
        with mock.patch.object(update, 'get', side_effect=response), mock.patch.object(update.time, 'sleep'):
            pages = list(update.recent_catalog_pages(date(2026, 12, 21), date(2026, 12, 21)))
        self.assertEqual(sum(len(page['data']) for page in pages), 201)

    def test_recent_catalog_keeps_all_day_windows(self):
        def response(url):
            from urllib.parse import urlsplit, parse_qs
            query = parse_qs(urlsplit(url).query)
            day = query['created[gte]'][0]
            return json.dumps({'meta': {'count': 1}, 'data': [{'id': day}]})
        with mock.patch.object(update, 'get', side_effect=response), mock.patch.object(update.time, 'sleep'):
            pages = list(update.recent_catalog_pages(date(2026, 12, 19), date(2026, 12, 23)))
        self.assertEqual([page['data'][0]['id'] for page in pages], [f'2026-12-{day}' for day in range(19,24)])

    def test_archive_links_accept_revised_annual_and_historic_files(self):
        html = '''<a href="/documents/zbior_danych_rciwn_2002_2005_wynik.zip/uuid">old</a>
        <a href="/documents/zbior_danych_rciwn_2026_20261101_wynik.zip">November</a>
        <a href="/documents/zbior_danych_rciwn_2026_20261201_wynik.zip/uuid?t=123&amp;x=2">December</a>'''
        links = update.archive_links(html)
        self.assertEqual(set(links), {'2002-2005', '2026'})
        self.assertIn('20261201', links['2026'])
        self.assertTrue(links['2026'].endswith('?t=123&x=2'))

    def test_archive_page_without_recognized_links_is_failure(self):
        with self.assertRaisesRegex(RuntimeError, 'No recognized RCN archive links'):
            update.archive_links('<title>Temporarily unavailable</title><a href="other.zip">other</a>')

    def test_stale_national_fallback_preserves_checkpoint(self):
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            root = data/'rcn/wfs'
            root.mkdir(parents=True)
            manifest = {'latest_source_version': '2026-12-17T10:02:56+00:00'}
            (root/'manifest.json').write_text(json.dumps(manifest))
            (root/'changes.parquet').write_bytes(b'unchanged checkpoint')
            with mock.patch.object(wfs_rcn, 'city_pages', side_effect=TimeoutError), mock.patch.object(wfs_rcn, 'national_pages', return_value=[]), mock.patch.object(wfs_rcn, 'national_latest', return_value='2026-11-10T09:12:48Z'):
                with self.assertRaisesRegex(RuntimeError, 'fallback is behind'):
                    wfs_rcn.update_wfs(data, mock.Mock())
            self.assertEqual(json.loads((root/'manifest.json').read_text()), manifest)
            self.assertEqual((root/'changes.parquet').read_bytes(), b'unchanged checkpoint')

    def test_partial_failure_then_recovery(self):
        with TemporaryDirectory() as tmp:
            data=Path(tmp); (data/'asking/content').mkdir(parents=True); (data/'asking/resources').mkdir(); (data/'rcn').mkdir()
            catalog=pd.DataFrame({'dataset_id':['d'],'resource_id':['r']}); catalog.to_parquet(data/'asking/catalog.parquet')
            pd.DataFrame({'unit_key':['u']}).to_parquet(data/'asking/content/seed.parquet')
            pd.DataFrame({'dataset_id':['d'],'resource_id':['r'],'date':['2026-12-20'],'attempt':[1],'warsaw_rows':[1],'status':['parsed']}).to_parquet(data/'asking/resources/seed.parquet')
            args=['update.py','--data',str(data),'--mode','daily']
            with mock.patch.object(sys,'argv',args), mock.patch.object(update,'refresh_catalog',return_value=(catalog, date(2026,12,19), date(2026,12,24))) as refresh,mock.patch.object(update,'process_batch',return_value=False) as batch,mock.patch.object(update,'update_rcn',side_effect=TimeoutError('archive down')) as archive,mock.patch.object(update,'update_wfs',side_effect=TimeoutError('WFS down')) as wfs:
                update.main(); saved=json.loads((data/'last_run.json').read_text()); self.assertEqual(saved['offers_status'],'checked'); self.assertEqual(saved['rcn_status'],'failed'); self.assertTrue((data/'last_daily_check.json').exists()); self.assertTrue((data/'asking/catalog.parquet').exists());
                archive.side_effect=None; wfs.side_effect=None; update.main(); saved=json.loads((data/'last_run.json').read_text()); self.assertEqual(saved['rcn_status'],'checked'); self.assertEqual(refresh.call_count,1); self.assertEqual(wfs.call_count,2); self.assertEqual(batch.call_count,2)

