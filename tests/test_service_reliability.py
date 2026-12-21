import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import subprocess
import tarfile
import io
import numpy as np
import pandas as pd
from ANALYTICS.market_index import weekly_index, BASE
from ANALYTICS.market_outlook import forecast
from ANALYTICS.service_health import operational_status

class ReliabilityTests(unittest.TestCase):
    def test_gap_and_recovery(self):
        rows=[]
        for offset in [0,1,3,4,5]:
            week=BASE+pd.Timedelta(weeks=offset)
            for unit in range(1200):
                rows.append(dict(week_end=week,snapshot_date=week,unit_key=str(unit),developer_key=str(unit%30),area_m2=40+unit%40,price_per_m2=(10000+unit*2)*(1+offset*.01),district='Wola',source_age_days=0,explicit_apartment=True,area_derived=False,identity_quality='developer_address_unit',latest_price_conflict=False))
        with TemporaryDirectory() as tmp:
            result,_=weekly_index(pd.DataFrame(rows),Path(tmp)); self.assertEqual(len(result),6)
            self.assertTrue(pd.isna(result.iloc[2].published_index)); self.assertTrue(pd.isna(result.iloc[3].published_index)); self.assertEqual(result.iloc[4].published_index,100.)
            self.assertGreater(result.iloc[5].published_index,100.); self.assertNotEqual(result.iloc[1].segment,result.iloc[5].segment); self.assertTrue(pd.isna(result.iloc[5].published_4w_change_pct))
            coverage=pd.read_csv(Path(tmp)/'offer_coverage.csv'); self.assertEqual(coverage.iloc[2].observed_n,0)
    def test_forecast_does_not_bridge_gap(self):
        w=pd.DataFrame({'segment':[1]*30+[np.nan]+[2]*3,'log_return':[.01]*30+[np.nan,np.nan,.01,.01]})
        self.assertTrue(np.isnan(forecast(w,len(w)-1,4,'ar1')))
    def test_failed_publication_preserves_previous_vintage(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); site=root/'site'; source=root/'source'; source.mkdir(); report=site/'weeks/2026-12-20/report.json'; report.parent.mkdir(parents=True); report.write_text('{"original":true}')
            original=report.read_bytes(); (source/'source_health.json').write_text(json.dumps({'rcn_wfs':{'status':'failed','last_success':'2026-12-20','last_attempt':'2026-12-27'},'catalog':{'status':'checked','last_success':'2026-12-27','last_attempt':'2026-12-27'}}))
            result=operational_status(site,source,'2026-12-27','build_failed',datetime(2026,12,28,12,tzinfo=timezone.utc)); self.assertEqual(result['latest_published_week'],'2026-12-20'); self.assertEqual(result['expected_week'],'2026-12-27'); self.assertEqual(result['sources']['rcn_wfs']['status'],'failed'); self.assertEqual(report.read_bytes(),original)

    def test_archive_export_excludes_partial_failed_build(self):
        with TemporaryDirectory() as tmp:
            repo=Path(tmp)/'repo'; repo.mkdir(); source=Path(tmp)/'source'; source.mkdir(); export=Path(tmp)/'export'; export.mkdir()
            def git(*args): return subprocess.check_output(['git','-C',str(repo),*args],stderr=subprocess.STDOUT)
            git('init'); git('config','user.name','Fixture'); git('config','user.email','fixture@example.invalid')
            good=repo/'site/weeks/2026-12-20/report.json'; good.parent.mkdir(parents=True); good.write_text('{"original":true}')
            git('add','site'); git('commit','-m','Initial complete vintage')
            bad=repo/'site/weeks/2026-12-27/report.json'; bad.parent.mkdir(parents=True); bad.write_text('{"partial":true}')
            packed=git('archive','HEAD','site')
            with tarfile.open(fileobj=io.BytesIO(packed)) as f: f.extractall(export,filter='data')
            result=operational_status(export/'site',source,'2026-12-27','build_failed',datetime(2026,12,28,12,tzinfo=timezone.utc)); self.assertEqual(result['latest_published_week'],'2026-12-20'); self.assertFalse((export/'site/weeks/2026-12-27').exists())

if __name__=='__main__': unittest.main()
