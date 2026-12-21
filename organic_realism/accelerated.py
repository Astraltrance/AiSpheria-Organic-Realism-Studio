"""Optional CUDA arithmetic; OpenCV remains the reference for Gaussian bands."""
import weakref
import numpy as np
from .engine import Engine as CPU, blur, grain_mix, light_gain, chromatics, film_response

class TensorRenderer:
    def __init__(self, engine, device):
        import torch
        self.t, self.device, self.e = torch, torch.device(device), engine
        self.x, self.y = map(self.upload, (engine.rgb, engine.y))
        self.details = {}
        self.bands = self.noise = None
        self._fields = {}
        self.frequency = None
        self.lighting = None

    def field(self, name, key, build, settings):
        if name not in self._fields or self._fields[name][0] != key:
            self._fields[name] = (key,self.upload(build(settings)))
        return self._fields[name][1]

    def upload(self, a):
        return self.t.as_tensor(np.ascontiguousarray(a), dtype=self.t.float32, device=self.device)
    def render(self, s, mask=None):
        t=self.t; x,y=self.x,self.y; e=self.e
        with t.inference_mode():
            if s.softness:
                x = x + (.006*s.softness)*self.upload(e.lens_delta(mask))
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
            if s.micro_detail or s.mid_detail or s.even_tone or s.adaptive_pores:
                if self.frequency is None:
                    self.frequency = tuple(map(self.upload,e.frequency_bands()))
                high,mid,tone,quiet = self.frequency
                delta = delta + high*(s.micro_detail*.010) + mid*(s.mid_detail*.006) + tone*(s.even_tone*.006)
                if s.adaptive_pores:
                    pores = self.field('pores',(s.texture_scale,s.variation),e.pores,s)
                    delta = delta + pores*quiet*(s.adaptive_pores*.00055)
            if s.organic:
                pores = self.field('pores',(s.texture_scale,s.variation),e.pores,s)
                delta = delta + pores*(.055*s.organic/100)
            if s.skin_grain:
                grain = self.field('grain',(s.grain_size,s.roughness),e.shaped_grain,s)
                delta = delta + grain*(.035*s.skin_grain/100)*(4*y*(1-y)).clamp(0,1).sqrt()
            weight_mask = self.upload(mask).clamp(0,1) if mask is not None else None
            if s.gloss or s.rolloff or s.fill:
                if self.lighting is None:
                    self.lighting = tuple(map(self.upload,e.light_fields()))
                gain = light_gain(self.lighting,s)
                if weight_mask is not None:
                    gain = gain*weight_mask
                x = x*(1+gain[...,None])
            if weight_mask is not None:
                delta = delta*weight_mask
            out=(x+delta[...,None]).clamp(0,1)
            out = chromatics(out, s, weight_mask, t)
            if s.film_grain and self.noise is None:
                self.noise = self.upload(e.noise)
            out = film_response(out, s, weight_mask, self.noise, t)
            if s.grain:
                # Explicit weighted sum avoids TF32 matmul precision changes.
                yy=out[...,0]*.2126+out[...,1]*.7152+out[...,2]*.0722
                weight=.35+.65*(4*yy*(1-yy)).clamp_min(0).sqrt()
                if self.noise is None:
                    self.noise = self.upload(e.noise)
                noise=self.noise
                if s.adaptive or s.grain_size!=1 or s.roughness!=50:
                    shaped = self.field('grain',(s.grain_size,s.roughness),e.shaped_grain,s)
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
                    self.accelerator=TensorRenderer(weakref.proxy(self),'cuda')
                result=self.accelerator.render(s,mask)
                self.backend='CUDA'; return result
            except Exception as exc:
                self.cuda_error=f'{type(exc).__name__}: {exc}'
                self.accelerator=None
        if not self.prefer_cuda: self.accelerator=None
        self.backend='CPU'
        return super().render(s,mask)
