from dataclasses import replace
import unittest

import numpy as np
from organic_realism.engine import Engine, PRESETS


class OpticalTests(unittest.TestCase):
    def test_softness_isolated_and_effective(self):
        x = np.zeros((64,64,3), np.float32)
        x[:, :32, 0] = 1
        x[:, 32::2, 2] = 1
        m = np.zeros(x.shape[:2], np.float32)
        m[:,32:] = 1
        e = Engine(x)
        s = PRESETS['Portrait Lens']
        y = e.render(s,m)
        np.testing.assert_array_equal(y[:,:32], x[:,:32])
        self.assertEqual(y[:,32:,0].max(), 0)
        self.assertLess(y[:,32:,2].std(), x[:,32:,2].std())
        np.testing.assert_allclose(e.render(s,m*.5), (x+y)/2, atol=1e-6)

    def test_shoulder_monotone(self):
        x = np.linspace(0,1,1024,dtype=np.float32)[None,:,None].repeat(3,2)
        y = Engine(x).render(replace(PRESETS['Neutral'],shoulder=100))
        np.testing.assert_array_equal(x[x<.65], y[x<.65])
        self.assertTrue((np.diff(y,axis=1)>0).all())
        self.assertLess(y.max(), .95)

    def test_grain_repeatable_and_local(self):
        x = np.full((96,96,3),.5,np.float32)
        x[:8] = 0
        x[-8:] = 1
        s = replace(PRESETS['Neutral'],film_grain=60)
        m = np.ones(x.shape[:2],np.float32)
        m[:,:48] = 0
        e = Engine(x)
        y = e.render(s,m)
        np.testing.assert_array_equal(y,Engine(x).render(s,m))
        np.testing.assert_array_equal(y[m==0], x[m==0])
        np.testing.assert_array_equal(y[x!=.5], x[x!=.5])
        self.assertGreater(y[8:-8,48:].std(),.01)
        np.testing.assert_array_equal(e.render(PRESETS['Neutral']),x)
