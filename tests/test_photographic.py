import unittest
from dataclasses import replace
import numpy as np
from organic_realism.engine import Engine, PRESETS
from organic_realism.accelerated import TensorRenderer

class PhotographicTests(unittest.TestCase):
    def setUp(self):
        self.x=np.full((96,128,3),.55,np.float32); self.e=Engine(self.x); self.s=PRESETS['Neutral']; self.m=np.zeros((96,128),np.float32); self.m[:,32:96]=1
    def test_local_synthetic(self):
        for k in ('organic','skin_grain'):
            s=replace(self.s,**{k:100}); out=self.e.render(s,self.m)
            np.testing.assert_array_equal(out[:,:32],self.x[:,:32]); np.testing.assert_array_equal(out[:,96:],self.x[:,96:]); self.assertGreater(float(out.std()),.0001)
            np.testing.assert_array_equal(out,self.e.render(s,self.m))
            np.testing.assert_array_equal(self.e.render(s,np.zeros_like(self.m)),self.x)
    def test_global_adaptive(self):
        s=replace(self.s,grain=50,adaptive=100,grain_size=2,roughness=80)
        out=self.e.render(s,np.zeros_like(self.m)); self.assertGreater(float(out.std()),.001)
        self.assertFalse(np.array_equal(out,self.e.render(replace(s,grain_size=1))))
        self.assertFalse(np.array_equal(out,self.e.render(replace(s,adaptive=0))))
    def test_neutral_shape_controls(self):
        np.testing.assert_array_equal(self.e.render(replace(self.s,adaptive=100,grain_size=3,roughness=100,texture_scale=3,variation=100)),self.x)
    def test_synthetic_scale(self):
        s=replace(self.s,organic=100)
        self.assertFalse(np.array_equal(self.e.render(s),self.e.render(replace(s,texture_scale=2))))
    def test_tensor_new_controls(self):
        try: import torch
        except ImportError: self.skipTest('optional torch')
        s=replace(self.s,organic=75,skin_grain=45,grain=35,adaptive=80,grain_size=2,roughness=70,texture_scale=2,variation=80)
        a=TensorRenderer(self.e,'cpu')
        for mask in (None,self.m,self.m*.5):
            np.testing.assert_allclose(a.render(s,mask),self.e.render(s,mask),atol=2e-6,rtol=0)
        if torch.cuda.is_available():
            np.testing.assert_allclose(TensorRenderer(self.e,'cuda').render(s,self.m),self.e.render(s,self.m),atol=2e-6,rtol=0)
    def test_preset_import(self):
        import json
        from organic_realism.preset_io import parse_presets
        s=replace(self.s,organic=55,grain_size=2)
        self.assertEqual(parse_presets(json.dumps({'Mine':vars(s)}))['Mine'],s)
        for data in ({'Mine':{'organic':101}},{'Mine':{'grain_size':0}},{'Neutral':{}},{'Mine':{'grain':float('nan')}}):
            with self.assertRaises(ValueError):parse_presets(json.dumps(data))
