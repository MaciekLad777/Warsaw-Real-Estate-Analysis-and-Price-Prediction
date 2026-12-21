import unittest
import numpy as np
import pandas as pd
from ANALYTICS.local_peers import compare, valid_reference, SPECS

class LocalComparableTests(unittest.TestCase):
    def fixture(self):
        rows=[]
        # Four developers with sharply different price levels. Target seller must never influence the reference.
        for g,price in [('target',50000),('a',10000),('b',20000),('c',30000)]:
            for i in range(12 if g=='a' else 5):
                rows.append(dict(unit_key=f'{g}/{i}',developer_key=g,longitude=21.0+i*.00001,latitude=52.23,area_m2=50+i*.1,observed_asking_price_per_m2=price,explicit_apartment=True,source_age_days=1,latest_price_conflict=False,price_consistency_conflict=False,usable_coordinates=True,location_conflict=False))
        return pd.DataFrame(rows)
    def test_equal_developer_balance_and_own_price_exclusion(self):
        x=self.fixture(); out=compare(x); self.assertEqual(out['balanced_2km'].reference.iloc[0],20000); self.assertEqual(out['local_2km'].reference.iloc[0],10000)
        changed=x.copy(); changed.loc[changed.developer_key.eq('target'),'observed_asking_price_per_m2']=55000
        self.assertEqual(compare(changed)['balanced_2km'].reference.iloc[0],20000)
    def test_dedup_profiles_and_support(self):
        x=self.fixture(); x=pd.concat([x,x.iloc[[5]].assign(unit_key='duplicate-other')],ignore_index=True); out=compare(x)['balanced_2km']; self.assertEqual(out.n_profiles.iloc[0],22); self.assertEqual(out.n_groups.iloc[0],3)
        x.loc[x.developer_key.eq('c'),'latest_price_conflict']=True; out=compare(x)['balanced_2km']; self.assertTrue(np.isnan(out.reference.iloc[0])); self.assertEqual(out.n_groups.iloc[0],2)
    def test_size_and_distance_restrictions(self):
        x=self.fixture(); x.loc[x.developer_key.eq('a'),'area_m2']=100; x.loc[x.developer_key.eq('b'),'longitude']=21.2; out=compare(x)['balanced_2km']; self.assertTrue(np.isnan(out.reference.iloc[0])); self.assertEqual(out.n_groups.iloc[0],1)
    def test_invalid_target_no_reference(self):
        x=self.fixture(); x.loc[0,'price_consistency_conflict']=True; self.assertFalse(valid_reference(x).iloc[0]); self.assertTrue(np.isnan(compare(x)['balanced_2km'].reference.iloc[0]))

if __name__=='__main__': unittest.main()
