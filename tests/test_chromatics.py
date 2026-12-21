from dataclasses import replace
import os
from pathlib import Path
import unittest

import numpy as np
from PIL import Image
from organic_realism import ai_skin, anatomy
from organic_realism.engine import PRESETS, luma
from organic_realism.accelerated import Engine


def hue_drift(x, y):
    # Angle on the R-Y, B-Y plane. Ignore near-neutral pixels.
    def opponent(rgb):
        v = rgb - luma(rgb)[..., None]
        return v[..., 0] + 1j*v[..., 2]
    a, b = opponent(x), opponent(y)
    valid = (abs(a) > .02) & (abs(b) > .02)
    return abs(np.angle((b*a.conj())[valid], deg=True)).max()


class Chromatics(unittest.TestCase):
    def test_gamut_and_luma(self):
        x = np.random.default_rng(42).random((120,128,3), dtype=np.float32)
        x[0] = 0
        x[1] = 1
        e = Engine(x)
        for level in (0,100):
            s = replace(PRESETS['Neutral'], chroma=level)
            y = e.render(s)
            self.assertLess(hue_drift(x,y), .002)
            for k in (0,100):
                z = e.render(replace(s, warmth=k, tint=100-k))
                self.assertTrue(((0 <= z) & (z <= 1)).all())
                np.testing.assert_allclose(luma(z), luma(x), atol=3e-7, rtol=0)
                np.testing.assert_array_equal(x[:2], z[:2])

    def test_mask_and_direction(self):
        x = np.full((80,80,3),.5,np.float32)
        e = Engine(x)
        for name, sign in [('Cool Skin',-1),('Warm Skin',1)]:
            s = PRESETS[name]
            y = e.render(s)
            self.assertTrue(((y[...,0]-y[...,2])*sign > 0).all())
            half = e.render(s,np.full(x.shape[:2],.5,np.float32))
            np.testing.assert_allclose(half,(x+y)/2,atol=1e-7)


class PrivatePortraits(unittest.TestCase):
    def test_five_portraits(self):
        default = Path(__file__).resolve().parents[2]/'PrivateTests'/'Portraits'
        folder = Path(os.environ.get('STUDIO_TEST_PORTRAITS',default))
        if not folder.exists() and 'STUDIO_TEST_PORTRAITS' not in os.environ:
            self.skipTest('Optional private portrait set absent')
        for i in range(1,6):
            with self.subTest(portrait=i):
                with Image.open(folder/f'{i:02}.png') as src:
                    im = src.convert('RGB')
                masks, _ = ai_skin.map_faces(im, True)
                m = np.asarray(anatomy.select(masks,'Protected face',im.size),dtype='f')/255
                x = np.asarray(im,dtype='f')/255
                self.assertTrue((m>.5).any() and (m==0).any())
                e = Engine(x)
                np.testing.assert_array_equal(e.render(PRESETS['Neutral'],m),x)
                for name in ('Soft Chroma','Warm Skin','Cool Skin'):
                    y = e.render(PRESETS[name],m)
                    np.testing.assert_array_equal(y[m==0],x[m==0])
                    self.assertGreater(abs(y-x).max(),.001)
                    self.assertLess(abs(luma(y)-luma(x)).max(),3e-7)
                    if name == 'Soft Chroma':
                        drift = hue_drift(x[m>.5],y[m>.5])
                        self.assertLess(drift,.002)
                for name in ('Portrait Lens','Film Shoulder','Analog Portrait'):
                    y = e.render(PRESETS[name],m)
                    np.testing.assert_array_equal(y[m==0], x[m==0])
                    self.assertTrue(np.isfinite(y).all())
                    if name == 'Film Shoulder':
                        low = luma(x) <= .65
                        np.testing.assert_array_equal(y[low], x[low])
                        self.assertTrue((y <= x).all())
                        if ((m>.5) & (luma(x)>.66)).any():
                            self.assertLess((y-x).min(), 0)
                    else:
                        self.assertGreater(abs(y-x).max(), 0)
                d = e.render(PRESETS['Soft Highlights'],m)-x
                print(f'Portrait {i} hue {drift:.6f} degrees, Soft Highlights mean RGB change {abs(d[m>.5]).mean()*255:.3f}')
