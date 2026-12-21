import unittest
import numpy as np
import pandas as pd
from ANALYTICS.valuation_monitor import (
    FEATURES,CATEGORIES,score_health,population_stability,quality_flags,persistent_flags,review_decision,metrics,cohort_metrics,post_release_population,evaluate_deeds
)

from ANALYTICS.valuation_challenger import review_window, release_gate

class MonitoringTests(unittest.TestCase):
    def fixture(self):
        x=pd.DataFrame({k:np.linspace(1,10,600) for k in FEATURES})
        x['district']='Wola'; x['valuation_mode']='geo'; x['area_derived']=False
        return x
    def test_reference_identical_and_unknown_category(self):
        x=self.fixture(); ref=score_health(x)
        same=score_health(x,ref)
        self.assertEqual(same['flags'],[])
        self.assertTrue(all(v==0 for v in same['drift'].values()))
        changed=x.copy(); changed['district']='new'
        self.assertIn('psi:district',score_health(changed,ref)['flags'])
    def test_missing_and_out_of_range_bins(self):
        x=self.fixture(); ref=score_health(x)
        changed=x.copy(); changed['area_m2']=1000; changed['tram_distance_km']=np.nan
        result=score_health(changed,ref)
        self.assertIn('psi:area_m2',result['flags'])
        self.assertIn('psi:tram_distance_km',result['flags'])
        self.assertTrue(all(sum(v['counts'])==len(x) for v in result['distribution'].values()))
    def test_source_shift_and_small_sample(self):
        x=self.fixture(); ref=score_health(x); changed=x.copy()
        changed.loc[:59,'valuation_mode']='unavailable'; changed.loc[:59,'area_derived']=True
        flags=score_health(changed,ref)['flags']
        self.assertIn('coverage_drop:estimated_share',flags)
        self.assertIn('derived_area_increase',flags)
        self.assertEqual(score_health(changed.head(10),ref)['flags'],[])
    def test_metrics_and_support(self):
        x=pd.DataFrame({'target_price_per_m2':[10000]*300,'prediction':[12000]*300,
                        'lower_80':[11000]*300,'upper_80':[13000]*300,
                        'lower_90':[10000]*300,'upper_90':[14000]*300})
        m=metrics(x); self.assertEqual(m['mae_pln_m2'],2000)
        self.assertAlmostEqual(m['median_bias_pct'],20)
        self.assertEqual(m['coverage_90'],1)
        self.assertEqual(quality_flags(m,'geo/primary'),['systematic_bias','undercoverage_80'])
        self.assertEqual(quality_flags({**m,'n':299},'geo/primary'),[])
    def test_consecutive_nonoverlapping_quality_flags(self):
        def row(month,flag='systematic_bias',supported=True):
            return {'month':month,'segment':'geo/primary','district':None,'supported':supported,'flags':[flag]}
        self.assertEqual(persistent_flags([row('2027-01'),row('2027-03')]),[])
        self.assertEqual(persistent_flags([row('2027-01'),row('2027-02',supported=False)]),[])
        self.assertEqual(persistent_flags([row('2027-01'),row('2027-02','mae_increase')]),[])
        self.assertEqual(len(persistent_flags([row('2027-01'),row('2027-02')])),1)
    def test_review_clears_after_recovery(self):
        def row(month,flags):
            return {'month':month,'segment':'geo/primary','district':None,'supported':True,'flags':flags}
        self.assertEqual(persistent_flags([row('2027-01',['systematic_bias']),row('2027-02',['systematic_bias']),row('2027-03',[])]),[])
    def test_review_requires_new_mature_data(self):
        b={'as_of':'2026-12-20','train_cutoff':'2026-05-31'}
        self.assertEqual(review_decision(b,'2026-12-20','2026-05-31',[],[])['status'],'monitoring')
        self.assertEqual(review_decision(b,'2027-03-28','2026-07-31',[],[])['status'],'investigate_waiting_for_mature_data')
        decision=review_decision(b,'2027-03-28','2026-08-31',[],[])
        self.assertEqual(decision['status'],'challenger_review_due')
        self.assertFalse(decision['automatic_promotion'])

    def test_delayed_outcome_selection(self):
        dates=['2026-12-31','2027-01-01','2027-01-31','2027-02-01','2027-02-28']
        raw=pd.DataFrame({'transaction_key':list('abcde'),'deed_date':dates,
                          'strict_eligible':True,'district':'Wola','market':'primary',
                          'longitude':21.,'latitude':52.2,'target_price_per_m2':10000.,
                          **{k:50. for k in FEATURES}})
        bundle={'as_of':'2026-12-20','districts':['Wola']}
        self.assertEqual(post_release_population(bundle,raw,'2027-02-10').transaction_key.tolist(),['b','c'])
        self.assertEqual(post_release_population(bundle,raw,'2027-02-28').transaction_key.tolist(),['b','c','d','e'])
        rows,predictions=evaluate_deeds(bundle,raw,'2026-12-31')
        self.assertEqual(rows,[])
        self.assertTrue(predictions.empty)
        raw.loc[1,'strict_eligible']=False
        self.assertEqual(post_release_population(bundle,raw,'2027-01-31').transaction_key.tolist(),['c'])
    def test_challenger_window_excludes_release_and_training_dates(self):
        bundle={'as_of':'2026-12-20','train_cutoff':'2026-05-31'}
        self.assertIsNone(review_window(bundle,'2026-05-31'))
        self.assertIsNone(review_window(bundle,'2027-03-31'))
        window=review_window(bundle,'2027-06-30')
        self.assertEqual(window['origin'],'2027-04-01')
        self.assertLess(window['candidate_train_cutoff'],window['origin'])
    def test_challenger_promotion_guards(self):
        old={'mae_pln_m2':2000,'median_bias_pct':1,'coverage_80':.81,'coverage_90':.91}
        new={**old,'mae_pln_m2':1800}
        rows=[{'segment':s,'supported':True,'champion':old,'challenger':new.copy(),'paired':{'ci_high_pln_m2':-30}}
              for s in ('geo/primary','geo/secondary','district/primary')]
        self.assertTrue(release_gate(rows)['pass'])
        rows[1]['challenger']['mae_pln_m2']=2200
        self.assertFalse(release_gate(rows)['pass'])
        self.assertFalse(release_gate(rows[:2])['pass'])

if __name__=='__main__': unittest.main()
