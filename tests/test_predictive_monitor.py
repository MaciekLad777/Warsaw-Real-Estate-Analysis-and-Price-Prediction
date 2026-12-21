import tempfile
import unittest
from pathlib import Path
import json
import numpy as np
import pandas as pd
from ANALYTICS.prediction_monitor import evaluate_repricing,mature_repricing,mature_outlook,prospective_summary,nonoverlapping_count
from ANALYTICS.predictive_audit import adaptive_prediction
from ANALYTICS.repricing_model import label_panel
from ANALYTICS.market_outlook import forecast_frame,forecast

class PredictionMonitoringTests(unittest.TestCase):
    def fixture(self):
        origin=pd.Timestamp('2026-12-20')
        previous=pd.DataFrame({'unit_key':['a','b','c'],'developer_key':'d','week_end':origin,'area_m2':50.,
                               'price_per_m2':10000.,'snapshot_date':origin,'selected':.1,'challenger':.2,'developer_prior':.15})
        labels=pd.DataFrame({'unit_key':['a','b'],'developer_key':'d','week_end':origin,'area_m2':50.,
                             'price_per_m2':[10000.,11000.],'snapshot_date':origin,'label':[1.,0.],
                             'full_distinct_followup':[False,True],'distinct_followup_snapshots':[1,4]})
        return origin,previous,labels
    def test_match_stable_origin_and_unmatched_bounds(self):
        origin,previous,labels=self.fixture()
        result=evaluate_repricing(previous,labels,origin,origin+pd.Timedelta(weeks=5),'fixture')
        self.assertEqual(result['matched_n'],1)
        self.assertEqual(result['unmatched_or_revised_n'],2)
        self.assertAlmostEqual(result['observability']['recorded_rate_all_scored'],1/3)
        self.assertEqual(result['observability']['upper_bound_all_scored'],1)
        self.assertEqual(result['metrics']['recorded_all']['selected']['n'],1)
    def test_missed_origin_recovery_and_dedup(self):
        origin,previous,labels=self.fixture()
        week=origin+pd.Timedelta(weeks=5)
        with tempfile.TemporaryDirectory() as tmp:
            history=Path(tmp); folder=history/str(origin.date()); folder.mkdir()
            previous.to_parquet(folder/'repricing.parquet',index=False)
            rows,_=mature_repricing(history,labels,week,'fixture')
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['target'],'2027-01-17')
            self.assertEqual(rows[0]['evaluated_at'],'2027-01-24')
            target=history/str(week.date()); target.mkdir()
            (target/'matured_repricing.json').write_text(json.dumps({'evaluations':[{'origin':rows[0]['origin'],'status':'evaluated'}]}))
            self.assertEqual(mature_repricing(history,labels,week+pd.Timedelta(weeks=1),'fixture')[0],[])
    def test_exact_forecast_window_and_catchup(self):
        dates=pd.date_range('2026-12-20',periods=9,freq='W-SUN')
        index=pd.DataFrame({'week_end':dates,'segment':1,'published_index':np.arange(100,109),'decrease_share':.01,'increase_share':.02})
        with tempfile.TemporaryDirectory() as tmp:
            history=Path(tmp); origin=history/'2026-12-20';origin.mkdir()
            specs=[dict(origin='2026-12-20',horizon=h,target_date=str(dates[h].date()),recipe='mean-drift',origin_index=100,origin_segment=1,research_prediction_pct=.1) for h in (4,8)]
            (origin/'outlook.json').write_text(json.dumps(specs))
            rows,_=mature_outlook(history,index,dates[-1],'fixture')
            self.assertEqual(len(rows),2)
            self.assertTrue(all(r['status']=='evaluated' for r in rows))
            self.assertAlmostEqual(rows[0]['actual_current_vintage_pct'],4.)
            gap=index.drop(index=2)
            missing,_=mature_outlook(history,gap,dates[-1],'fixture')
            self.assertTrue(all(r['status']=='unavailable_supported_outcome' for r in missing))
            self.assertEqual(prospective_summary([],rows)['outlook'][0]['origins'],1)
    def test_calendar_nonoverlap_with_missing_origins(self):
        self.assertEqual(nonoverlapping_count(pd.to_datetime(['2027-01-03','2027-01-10','2027-02-07','2027-03-14']),4),3)
    def test_adaptive_prediction_cannot_use_immature_label(self):
        origin=pd.Timestamp('2027-01-03')
        panel=pd.DataFrame({'developer_key':['a','b','a'],'label_available_date':[origin-pd.Timedelta(days=1),origin-pd.Timedelta(days=7),origin],
                            'label':[1.,0.,1.]})
        test=pd.DataFrame({'developer_key':['a','new']})
        result=adaptive_prediction(panel,test,origin,'developer',8)
        panel.loc[2,'label']=0
        np.testing.assert_array_equal(result,adaptive_prediction(panel,test,origin,'developer',8))
        self.assertAlmostEqual(result[0],51/101);self.assertEqual(result[1],.5)
    def test_distinct_snapshot_and_maturity(self):
        dates=pd.date_range('2026-01-04',periods=5,freq='W-SUN')
        rows=pd.DataFrame({'unit_key':'a','developer_key':'d','week_end':dates,
                           'snapshot_date':[dates[0],dates[1],dates[1],dates[3],dates[4]],
                           'area_m2':50.,'price_per_m2':10000.})
        result=label_panel(rows,dates[-1])
        self.assertEqual(result.iloc[0].distinct_followup_snapshots,3)
        self.assertFalse(result.iloc[0].full_distinct_followup)
        self.assertTrue(pd.isna(label_panel(rows,dates[-2]).iloc[0].label))
    def test_calendar_gap_suppresses_target(self):
        dates=pd.date_range('2026-01-04',periods=20,freq='W-SUN')
        index=pd.DataFrame({'week_end':dates,'segment':1,'published_index':np.arange(100,120),'decrease_share':.01,'increase_share':.02}).drop(index=5)
        w=forecast_frame(index,4)
        self.assertEqual(len(w),20);self.assertTrue(pd.isna(w.loc[2,'target']))
        self.assertTrue(np.isnan(forecast(w,7,4,'ar1')))

if __name__=='__main__': unittest.main()
