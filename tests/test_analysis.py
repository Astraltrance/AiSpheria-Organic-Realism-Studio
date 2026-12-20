import unittest
import numpy as np
from organic_realism.analysis import analyze,recommend
from organic_realism.engine import PRESETS,Engine

class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.x=np.full((128,128,3),.55,np.float32); self.m=np.zeros((128,128),np.float32); self.m[16:112,16:112]=1
    def test_mask_required(self):
        for m in (None,np.zeros_like(self.m),np.ones((2,2))):
            with self.assertRaises(ValueError): analyze(self.x,m)
    def test_background_excluded(self):
        a=analyze(self.x,self.m); x=self.x.copy(); x[self.m==0]=1
        b=analyze(x,self.m)
        self.assertAlmostEqual(a.median,b.median,places=5); self.assertAlmostEqual(a.fine_detail,b.fine_detail,places=5); self.assertAlmostEqual(a.local_peaks,b.local_peaks,places=3)
    def test_smooth_vs_detailed(self):
        x=self.x.copy(); x[::2]+= .05; x[1::2]-=.05
        self.assertGreater(recommend(analyze(self.x,self.m)).organic,recommend(analyze(x,self.m)).organic)
    def test_highlight_response(self):
        self.assertGreater(recommend(analyze(self.x+.3,self.m)).highlights,recommend(analyze(self.x,self.m)).highlights)
    def test_neutral_intensity(self):
        self.assertEqual(recommend(analyze(self.x,self.m),0),PRESETS['Neutral'])
    def test_locality(self):
        s=recommend(analyze(self.x,self.m)); out=Engine(self.x).render(s,self.m)
        np.testing.assert_array_equal(out[self.m==0],self.x[self.m==0]); self.assertEqual(s.grain,0); self.assertEqual(s.skin_grain,0)
    def test_masked_filter_invariance(self):
        x=np.random.default_rng(42).random(self.x.shape,dtype=np.float32)
        changed=x.copy(); changed[self.m==0]=0
        self.assertEqual(analyze(x,self.m),analyze(changed,self.m))
    def test_suggested_tensor_parity(self):
        try: import torch
        except ImportError: self.skipTest('optional torch')
        from organic_realism.accelerated import TensorRenderer
        x=np.random.default_rng(1).random(self.x.shape,dtype=np.float32)*.3+.5
        e=Engine(x); s=recommend(analyze(x,self.m),.75)
        np.testing.assert_allclose(TensorRenderer(e,'cpu').render(s,self.m),e.render(s,self.m),atol=2e-6,rtol=0)
        if torch.cuda.is_available():
            np.testing.assert_allclose(TensorRenderer(e,'cuda').render(s,self.m),e.render(s,self.m),atol=2e-6,rtol=0)
