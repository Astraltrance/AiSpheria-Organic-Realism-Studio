import unittest
import numpy as np
from organic_realism import Engine, Settings
class TestEngine(unittest.TestCase):
    def setUp(self): self.x=np.random.default_rng(1).random((64,80,3),dtype=np.float32); self.e=Engine(self.x)
    def test_neutral(self): np.testing.assert_array_equal(self.e.render(Settings(0,4,0,0,100)),self.x)
    def test_mask(self):
        m=np.zeros((64,80),np.float32); m[:,20:40]=1
        y=self.e.render(Settings(80,4,30,0,80),m); np.testing.assert_array_equal(y[:,:20],self.x[:,:20]); self.assertGreater(np.abs(y[:,20:40]-self.x[:,20:40]).mean(),0)
    def test_global_grain(self):
        y=self.e.render(Settings(0,4,0,30,100),np.zeros((64,80))); self.assertGreater(np.abs(y-self.x).mean(),0)
    def test_determinism(self): np.testing.assert_array_equal(self.e.render(Settings()),self.e.render(Settings()))
    def test_bounds(self):
        y=self.e.render(Settings(100,12,100,100,0)); self.assertTrue(np.isfinite(y).all()); self.assertTrue((y>=0).all() and (y<=1).all())
if __name__=='__main__':unittest.main()

class HighlightTest(unittest.TestCase):
    def test_highlight_local(self):
        x=np.full((40,60,3),.75,np.float32); m=np.zeros((40,60),np.float32); m[:,30:]=1
        e=Engine(x); out=e.render(Settings(0,4,0,0,100,100),m)
        np.testing.assert_array_equal(out[:,:30],x[:,:30]); self.assertGreater(float((x[:,30:]-out[:,30:]).mean()),.12)
    def test_highlight_independent(self):
        x=np.full((20,20,3),.6,np.float32); e=Engine(x)
        a=e.render(Settings(0,4,0,0,0,50)); b=e.render(Settings(0,4,0,0,100,50)); np.testing.assert_array_equal(a,b)
        self.assertLess(float(a.mean()),.55)

class AdvancedTests(unittest.TestCase):
    def setUp(self):
        yy,xx=np.mgrid[:96,:128]; y=(.42+.23*np.exp(-((xx-64)**2+(yy-48)**2)/110)+.015*np.sin(xx*2)).astype(np.float32)
        self.x=np.repeat(y[...,None],3,axis=2); self.e=Engine(self.x); self.neutral=Settings(0,4,0,0,100)
    def test_advanced_local(self):
        from dataclasses import replace
        m=np.zeros(self.x.shape[:2],np.float32); m[:,32:96]=1
        for k in ('fine','contrast','sheen'):
            out=self.e.render(replace(self.neutral,**{k:100}),m)
            np.testing.assert_array_equal(out[:,:32],self.x[:,:32]); np.testing.assert_array_equal(out[:,96:],self.x[:,96:]); self.assertGreater(np.abs(out-self.x).max(),.0001)
    def test_sheen_direction_and_flat(self):
        from dataclasses import replace
        out=self.e.render(replace(self.neutral,sheen=100)); self.assertLess(out[48,64,0],self.x[48,64,0]); self.assertTrue((out<=self.x+1e-7).all())
        flat=np.full((64,64,3),.55,np.float32); np.testing.assert_allclose(Engine(flat).render(replace(self.neutral,fine=100,contrast=100,sheen=100)),flat,atol=1e-6)
    def test_advanced_cache_and_soft_mask(self):
        from dataclasses import replace
        s=replace(self.neutral,fine=100,contrast=100,sheen=100)
        out=self.e.render(s); bands=self.e.bands; half=self.e.render(s,np.full(self.x.shape[:2],.5,np.float32))
        self.assertIs(self.e.bands,bands); np.testing.assert_allclose(half,(out+self.x)/2,atol=1e-6)
    def test_legacy_defaults(self):
        self.assertEqual(Settings(**{'texture':20,'radius':4,'dewax':0,'grain':0,'preserve':85,'highlights':8}).fine,0)
        self.assertEqual(self.e.render(self.neutral).tobytes(),self.x.tobytes()); self.assertIsNone(self.e.bands)
