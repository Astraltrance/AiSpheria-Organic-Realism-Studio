"""Optional CUDA arithmetic; OpenCV remains the reference for Gaussian bands."""
import numpy as np
from .engine import Engine as CPU, blur, grain_mix

class TensorRenderer:
    def __init__(self, engine, device):
        import torch
        self.t, self.device, self.e = torch, torch.device(device), engine
        self.x, self.y, self.noise = map(self.upload, (engine.rgb, engine.y, engine.noise))
        self.details = {}; self.bands = None; self.synthetic = None; self.synthetic_key = None
    def upload(self, a):
        return self.t.as_tensor(np.ascontiguousarray(a), dtype=self.t.float32, device=self.device)
    def render(self, s, mask=None):
        t=self.t; x,y=self.x,self.y; e=self.e
        with t.inference_mode():
            r=round(max(.25,s.radius*e.scale),2)
            if s.texture:
                if r not in self.details:
                    if len(self.details)>=5: self.details.clear()
                    self.details[r]=self.upload(e.y-blur(e.y,r))
                d=self.details[r]; detail=d*(1.15*s.texture/100)/(1+d.abs()*12)
            else: detail=0.
            w=((y-.35)/.65).clamp(0,1)
            reduction=.20*(s.dewax/100)*w*w
            reduction*=1-(s.preserve/100)*((y-.55)/.45).clamp(0,1)
            h=((y-.18)/.72).clamp(0,1); h=h*h*(3-2*h)
            delta=detail-reduction-.32*(s.highlights/100)*h*y
            if s.fine or s.contrast or s.sheen:
                if self.bands is None: self.bands=tuple(map(self.upload,e.advanced_bands()))
                fine,medium,sheen=self.bands
                delta=delta+fine*(1.8*s.fine/100)+medium*(1.1*s.contrast/100)-sheen*(s.sheen/100)
            if s.organic or s.skin_grain or (s.grain and (s.adaptive or s.grain_size!=1 or s.roughness!=50)):
                key=(s.texture_scale,s.variation,s.grain_size,s.roughness)
                if key!=self.synthetic_key:
                    self.synthetic=tuple(map(self.upload,e.synthetic_fields(s))); self.synthetic_key=key
                organic,g=self.synthetic
                if s.organic or s.skin_grain: delta=delta+organic*(.055*s.organic/100)+g*(.035*s.skin_grain/100)*(4*y*(1-y)).clamp(0,1).sqrt()
            if mask is not None: delta=delta*self.upload(mask).clamp(0,1)
            out=(x+delta[...,None]).clamp(0,1)
            if s.grain:
                # Explicit weighted sum avoids TF32 matmul precision changes.
                yy=out[...,0]*.2126+out[...,1]*.7152+out[...,2]*.0722
                weight=.35+.65*(4*yy*(1-yy)).clamp_min(0).sqrt()
                noise=self.noise
                if s.adaptive or s.grain_size!=1 or s.roughness!=50:
                    shaped = self.synthetic[1]
                    mix = grain_mix(s)
                    noise = shaped if mix == 1 else self.noise + mix*(shaped-self.noise)
                    a=s.adaptive/100
                    weight=weight*(1-a)+a*(.15+.85*(4*yy*(1-yy)).clamp(0,1).sqrt())*(1-.45*yy)
                out=(out+(noise*weight*(s.grain/100)*.065)[...,None]).clamp(0,1)
            return out.cpu().numpy()

class Engine(CPU):
    def __init__(self,*args,prefer_cuda=False,**kwargs):
        super().__init__(*args,**kwargs)
        self.prefer_cuda=prefer_cuda; self.accelerator=None; self.backend='CPU'; self.cuda_error=None
    def render(self,s,mask=None):
        if self.prefer_cuda and self.cuda_error is None:
            try:
                if self.accelerator is None:
                    import torch
                    if not torch.cuda.is_available(): raise RuntimeError('CUDA unavailable; install CUDA PyTorch and check driver')
                    self.accelerator=TensorRenderer(self,'cuda')
                result=self.accelerator.render(s,mask)
                self.backend='CUDA'; return result
            except Exception as exc:
                self.cuda_error=f'{type(exc).__name__}: {exc}'
                self.accelerator=None
        if not self.prefer_cuda: self.accelerator=None
        self.backend='CPU'
        return super().render(s,mask)
