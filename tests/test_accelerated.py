import unittest
from unittest.mock import patch
import numpy as np
from organic_realism.engine import Engine as CPU, PRESETS
from organic_realism.accelerated import Engine, TensorRenderer
try:
    import torch
except ImportError:
    torch=None

class AccelerationTests(unittest.TestCase):
    def setUp(self):
        self.x=np.random.default_rng(42).random((64,80,3),dtype=np.float32)
        self.mask=np.zeros((64,80),np.float32); self.mask[:,20:60]=.7
    def test_cpu_default(self):
        e=Engine(self.x); s=PRESETS['Organic Ultra']; np.testing.assert_array_equal(e.render(s,self.mask),CPU(self.x).render(s,self.mask)); self.assertEqual(e.backend,'CPU')
    def test_fallback(self):
        e=Engine(self.x,prefer_cuda=True); e.accelerator=type('Fail',(),{'render':lambda *a: (_ for _ in ()).throw(RuntimeError('simulated OOM'))})()
        s=PRESETS['Organic Ultra']; np.testing.assert_array_equal(e.render(s,self.mask),CPU(self.x).render(s,self.mask)); self.assertEqual(e.backend,'CPU'); self.assertIn('OOM',e.cuda_error)
    def parity(self,device):
        e=CPU(self.x); a=TensorRenderer(e,device)
        for s in PRESETS.values():
            for m in (None,self.mask,np.zeros_like(self.mask)):
                np.testing.assert_allclose(a.render(s,m),e.render(s,m),atol=2e-6,rtol=0)
        out=a.render(PRESETS['Organic Ultra'],self.mask)
        np.testing.assert_array_equal(out[:,:20],self.x[:,:20])
    @unittest.skipIf(torch is None,'optional torch not installed')
    def test_tensor_cpu_parity(self): self.parity('cpu')
    @unittest.skipUnless(torch is not None and torch.cuda.is_available(),'CUDA unavailable')
    def test_cuda_parity(self): self.parity('cuda')
