import unittest
import numpy as np
import pandas as pd
from ANALYTICS.prediction_validation import top_fraction,reliability_bins,observation_summary

class PredictiveValidationTests(unittest.TestCase):
    def test_constant_tie_is_base_rate_and_permutation_invariant(self):
        y=np.r_[np.ones(20),np.zeros(80)]; p=np.ones(100)*.1
        for perm in (np.arange(100),np.random.default_rng(42).permutation(100)):
            score=top_fraction(y[perm],p[perm])
            self.assertAlmostEqual(score['top_decile_precision'],.2)
            self.assertAlmostEqual(score['top_decile_lift'],1.)
            self.assertEqual(score['boundary_tie_n'],100)
            self.assertEqual(score['top_decile_precision_min'],0)
            self.assertEqual(score['top_decile_precision_max'],1)
    def test_partial_boundary_tie_bounds(self):
        r=top_fraction([1,0,1,1,0,0,0,0,0,0],[.9,.8,.8,.8,.8,.1,.1,.1,.1,.1],.3)
        self.assertAlmostEqual(r['top_decile_precision'],2/3)
        self.assertAlmostEqual(r['top_decile_precision_min'],1/3)
        self.assertAlmostEqual(r['top_decile_precision_max'],1)
    def test_equal_probabilities_never_split_bins(self):
        rows=reliability_bins([0,1,0,1],[.02]*4)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['n'],4)
    def test_observation_bounds(self):
        rows=pd.DataFrame({'label':[1,0,0,1],'full_distinct_followup':[False,True,False,True]})
        r=observation_summary(rows)
        self.assertEqual(r['recorded_rate'],.5)
        self.assertEqual(r['unresolved'],1)
        self.assertEqual(r['upper_bound'],.75)
        self.assertAlmostEqual(r['observable_rate'],2/3)

if __name__=='__main__': unittest.main()
