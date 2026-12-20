import gc
import json
import tempfile
import tkinter as tk
import unittest
import weakref
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image

from app import Studio
from organic_realism.calibrate import compare, mask_scores
from organic_realism.engine import PRESETS, Engine
from organic_realism.accelerated import Engine as Hybrid
from organic_realism.image_io import output_image
from update import official_digest, verified_install


class Quality(unittest.TestCase):
    def setUp(self):
        self.x = np.random.default_rng(140).random((64,96,3),dtype='f')
        self.e = Engine(self.x)

    def test_independent_fields(self):
        self.e.render(PRESETS['Organic Ultra'])
        self.assertIsNone(self.e._noise)
        self.e.render(PRESETS['Photographic Finish'])
        self.assertIsNone(self.e._pores)
        grain = self.e._grain
        self.e.render(PRESETS['Organic Pore Study'])
        self.assertIs(self.e._grain,grain)
        pores = self.e._pores
        self.e.render(replace(PRESETS['Photographic Finish'],roughness=60))
        self.assertIs(self.e._pores,pores)

    def test_cached_matches_fresh(self):
        s = PRESETS['Organic Pore Study']
        for k in (20,95,20):
            changed = replace(s,skin_grain=30,grain=10,roughness=k,variation=100-k)
            np.testing.assert_array_equal(self.e.render(changed),Engine(self.x).render(changed))

    def test_cuda_lifetime(self):
        try:
            import torch
        except ImportError:
            self.skipTest('No torch')
        if not torch.cuda.is_available():
            self.skipTest('No CUDA')
        gc.disable()
        try:
            e = Hybrid(self.x,prefer_cuda=True)
            e.render(PRESETS['Organic Ultra'])
            self.assertEqual(e.backend,'CUDA')
            ref = weakref.ref(e)
            del e
            self.assertIsNone(ref())
        finally:
            gc.enable()

    def test_masks_and_calibration(self):
        mask = np.zeros(self.x.shape[:2],dtype='uint8')
        mask[10:30,20:60] = 255
        self.assertEqual(mask_scores(mask,mask),dict(iou=1.,mean_edge_px=0.))
        shifted = mask_scores(mask,np.roll(mask,4,axis=1))
        self.assertLess(shifted['iou'],1.)
        self.assertGreater(shifted['mean_edge_px'],0.)
        src = np.rint(self.x*255).astype('uint8')
        target = Engine(src.astype('f')/255).render(PRESETS['Affinity V4 Ultra'],mask/np.float32(255))
        rows = list(compare(src,np.asarray(output_image(target,None)),mask))
        self.assertEqual(min(row['mae'] for row in rows),0.)
        self.assertTrue(all(row['outside']==0 for row in rows if not PRESETS[row['preset']].grain))
        with self.assertRaises(ValueError):
            list(compare(src,src[:-1]))

    def test_fit_proof_matches_export(self):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('Desktop required')
        self.addCleanup(root.destroy)
        s = Studio(root)
        s.auto_on_open.set(False)
        root.geometry('1050x720')
        root.update()
        with tempfile.TemporaryDirectory() as d:
            src = Path(d)/'input.png'
            Image.fromarray(np.rint(self.x*255).astype('uint8')).resize((1440,960)).save(src)
            s.open_path(src)
            s.set_mask(Image.linear_gradient('L').resize((1440,960)),'test')
            s.preset.set('Photographic Finish')
            s.apply_preset()
            s.proof_fit.set(True)
            root.after_cancel(s.pending)
            s.render()
            self.assertIsNotNone(s.full_engine)
            expected = Engine(np.asarray(s.original,dtype='f')/255).render(
                s.settings(),np.asarray(s.mask,dtype='f')/255)
            proof = output_image(expected,None)
            proof.thumbnail((s.view.winfo_width(),s.view.winfo_height()),Image.Resampling.LANCZOS)
            np.testing.assert_array_equal(np.asarray(proof),np.asarray(s.clean_after))
            s.proof_fit.set(False)
            s.render()
            self.assertIsNone(s.full_engine)

    def test_official_asset_and_wrong_digest(self):
        name = 'AiSpheria-Organic-Realism-Studio-v0.14.0.zip'
        data = dict(tag_name='v0.14.0',draft=False,prerelease=False,
                    assets=[dict(name=name,digest='sha256:'+'1'*64)])
        with patch('update.urllib.request.urlopen') as request:
            request.return_value.__enter__.return_value.read.return_value = json.dumps(data)
            self.assertEqual(official_digest(name),'1'*64)
            with self.assertRaises(ValueError):
                official_digest('unrelated.zip')
        with tempfile.TemporaryDirectory() as d:
            file = Path(d)/name
            file.write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError,'checksum mismatch'):
                verified_install(file,'1'*64,d)
            self.assertEqual(list(Path(d).iterdir()),[file])
