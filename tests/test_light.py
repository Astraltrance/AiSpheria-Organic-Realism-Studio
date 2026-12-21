import unittest
from dataclasses import replace
import numpy as np
from organic_realism.engine import Engine, PRESETS
from organic_realism.preset_io import parse_presets


class LightTests(unittest.TestCase):
    def setUp(self):
        y,x = np.indices((128,128))
        self.v = (.25+.55*np.exp(-((x-64)**2+(y-64)**2)/240)).astype('f')
        self.rgb = np.repeat(self.v[...,None],3,axis=-1)
        self.neutral = PRESETS['Neutral']

    def test_selective_shine(self):
        s = replace(self.neutral,gloss=100)
        engine = Engine(self.rgb)
        out = engine.render(s)
        self.assertLess(out[64,64,0],.77)
        self.assertEqual(out[0,0,0],self.rgb[0,0,0])
        self.assertIs(engine.light_fields(),engine.light_fields())
        flat = np.full_like(self.rgb,.8)
        np.testing.assert_array_equal(Engine(flat).render(s),flat)

    def test_glint_guard(self):
        self.rgb[64,64]=1
        e=Engine(self.rgb)
        s=PRESETS['Soft Highlights']
        low=e.render(replace(s,glints=0))
        high=e.render(replace(s,glints=100))
        self.assertGreater(high[64,64,0],low[64,64,0]+.05)
        self.assertAlmostEqual(float(high[64,64,0]),1,places=5)

    def test_rolloff_monotone(self):
        ramp=np.linspace(0,1,512,dtype='f')
        rgb=np.repeat(ramp[None,:,None],3,axis=2)
        out=Engine(rgb).render(replace(self.neutral,rolloff=100,glints=0))[0,:,0]
        self.assertTrue((np.diff(out)>0).all())
        np.testing.assert_array_equal(out[:275],ramp[:275])
        self.assertAlmostEqual(float(out[-1]),.84,places=5)

    def test_fill_hue_and_black(self):
        rgb=np.full_like(self.rgb,[.24,.15,.08])
        rgb[0,0]=0
        out=Engine(rgb).render(replace(self.neutral,fill=100))
        self.assertTrue((out[40,40]>rgb[40,40]).all())
        np.testing.assert_array_equal(out[0,0],0)
        ratios=out[40,40]/rgb[40,40]
        np.testing.assert_allclose(ratios,ratios[0],atol=1e-6)

    def test_mask_and_legacy(self):
        e=Engine(self.rgb)
        e.render(parse_presets('{"old":{"grain":0}}')['old'])
        self.assertIsNone(e._lighting)
        for key in ('gloss','rolloff','fill'):
            s=replace(self.neutral,**{key:80})
            out=e.render(s)
            np.testing.assert_array_equal(e.render(s,self.v*0),self.rgb)
            np.testing.assert_allclose(e.render(s,self.v*0+.5),(self.rgb+out)/2,atol=2e-7)
            with self.assertRaises(ValueError):
                parse_presets('{"x":{"'+key+'":101}}')
