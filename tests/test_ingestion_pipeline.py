import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import sys
import pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'live_data'))
from live_data import update

class IngestionPipelineTests(TestCase):
    def test_partial_failure_then_recovery(self):
        with TemporaryDirectory() as tmp:
            data=Path(tmp); (data/'asking/content').mkdir(parents=True); (data/'asking/resources').mkdir(); (data/'rcn').mkdir()
            catalog=pd.DataFrame({'dataset_id':['d'],'resource_id':['r']}); catalog.to_parquet(data/'asking/catalog.parquet')
            pd.DataFrame({'unit_key':['u']}).to_parquet(data/'asking/content/seed.parquet')
            pd.DataFrame({'dataset_id':['d'],'resource_id':['r'],'date':['2026-12-20'],'attempt':[1],'warsaw_rows':[1],'status':['parsed']}).to_parquet(data/'asking/resources/seed.parquet')
            args=['update.py','--data',str(data),'--mode','daily']
            with mock.patch.object(sys,'argv',args), mock.patch.object(update,'refresh_catalog',return_value=catalog) as refresh,mock.patch.object(update,'process_batch',return_value=False) as batch,mock.patch.object(update,'update_rcn',side_effect=TimeoutError('archive down')) as archive,mock.patch.object(update,'update_wfs',side_effect=TimeoutError('WFS down')) as wfs:
                update.main(); saved=json.loads((data/'last_run.json').read_text()); self.assertEqual(saved['offers_status'],'checked'); self.assertEqual(saved['rcn_status'],'failed'); self.assertTrue((data/'last_daily_check.json').exists()); self.assertTrue((data/'asking/catalog.parquet').exists());
                archive.side_effect=None; wfs.side_effect=None; update.main(); saved=json.loads((data/'last_run.json').read_text()); self.assertEqual(saved['rcn_status'],'checked'); self.assertEqual(refresh.call_count,1); self.assertEqual(wfs.call_count,2); self.assertEqual(batch.call_count,2)

