import unittest
from dataclasses import replace
import numpy as np
from organic_realism.engine import Engine, PRESETS
from organic_realism.preset_io import parse_presets


class FrequencyTests(unittest.TestCase):
    def setUp(self):
        y,x = np.indices((128,192))
        field = .5+.02*np.sin(x*.15)+.006*np.cos(y*2)
        self.x = np.repeat(field[...,None],3,axis=2).astype('f')
        self.e = Engine(self.x)
        self.neutral = PRESETS['Neutral']

    def test_legacy_defaults_and_lazy_cache(self):
        settings = parse_presets('{"Vintage":{"grain":0}}')['Vintage']
        self.e.render(settings)
        self.assertIsNone(self.e._frequency)
        with self.assertRaises(ValueError):
            parse_presets('{"Bad":{"micro_detail":101}}')

    def test_independent_masked_controls(self):
        mask = np.zeros(self.x.shape[:2],dtype='f')
        mask[:,50:] = .5
        for key in ('micro_detail','mid_detail','even_tone','adaptive_pores'):
            s = replace(self.neutral,**{key:100})
            full = self.e.render(s)
            self.assertGreater(np.abs(full-self.x).max(),.0001)
            actual = self.e.render(s,mask)
            np.testing.assert_array_equal(actual[:,:50],self.x[:,:50])
            np.testing.assert_allclose(actual,self.x+(full-self.x)*mask[...,None],atol=1e-7)
            np.testing.assert_array_equal(actual,self.e.render(s,mask))

    def test_edge_protection(self):
        self.x[:,:96] = .15
        self.x[:,96:] = .85
        e = Engine(self.x)
        high,mid,tone,quiet = e.frequency_bands()
        self.assertLess(quiet[:,95:97].max(),.05)
        self.assertLess(np.abs(high[:,95:97]).max(),.01)
        self.assertIs(e.frequency_bands(),e.frequency_bands())

    def test_tone_flattening_and_detail_gain(self):
        tone = self.e.render(replace(self.neutral,even_tone=90))
        high = self.e.render(replace(self.neutral,micro_detail=90))
        self.assertLess(tone.mean(axis=0).std(),self.x.mean(axis=0).std())
        self.assertGreater(high.mean(axis=1).std(),self.x.mean(axis=1).std())
