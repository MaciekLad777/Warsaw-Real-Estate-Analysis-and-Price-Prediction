import unittest
import numpy as np
import pandas as pd
from ANALYTICS.valuation_monitor import (
    FEATURES,CATEGORIES,score_health,population_stability,quality_flags,persistent_flags,review_decision,metrics,cohort_metrics
)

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
    def test_review_requires_new_mature_data(self):
        b={'as_of':'2026-12-20','train_cutoff':'2026-05-31'}
        self.assertEqual(review_decision(b,'2026-12-20','2026-05-31',[],[])['status'],'monitoring')
        self.assertEqual(review_decision(b,'2027-03-28','2026-07-31',[],[])['status'],'investigate_waiting_for_mature_data')
        decision=review_decision(b,'2027-03-28','2026-08-31',[],[])
        self.assertEqual(decision['status'],'challenger_review_due')
        self.assertFalse(decision['automatic_promotion'])

if __name__=='__main__': unittest.main()
