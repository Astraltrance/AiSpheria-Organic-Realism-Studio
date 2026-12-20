"""Conservative, mask-aware recommendations; no learned quality score."""
from dataclasses import dataclass, replace
import numpy as np
from .engine import luma, blur, PRESETS

@dataclass(frozen=True)
class Analysis:
    coverage: float
    median: float
    bright_fraction: float
    fine_detail: float
    local_peaks: float


def analyze(rgb, mask, scale=1.):
    rgb=np.asarray(rgb,dtype=np.float32)
    if rgb.ndim!=3 or rgb.shape[-1]!=3 or not np.isfinite(rgb).all() or rgb.min()<0 or rgb.max()>1:
        raise ValueError('Expected finite RGB in [0,1]')
    if mask is None: raise ValueError('A skin mask is required for skin analysis.')
    m=np.asarray(mask,dtype=np.float32)
    if m.shape!=rgb.shape[:2] or not np.isfinite(m).all(): raise ValueError('Invalid skin mask')
    if not 0 < scale <= 1: raise ValueError('Invalid preview scale')
    inside=m>=.8
    # Avoid boundary contamination from hair, clothes and background.
    import cv2
    # Analysis works at preview-pixel scales. A reduced preview cannot resolve
    # all of the original microdetail; this is a heuristic, not a physical measurement.
    radius=max(1,int(np.ceil(12*max(.5,scale))))
    core=cv2.erode(inside.astype('uint8'),np.ones((2*radius+1,2*radius+1),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)
    if core.sum()<128: raise ValueError('Too little confidently masked skin. Refine the mask and retry.')
    y=luma(rgb); w=inside.astype(np.float32)
    # Normalized masked convolution prevents outside-mask pixels influencing scores.
    def masked_blur(sigma):
        return blur(y*w,sigma)/np.maximum(blur(w,sigma),1e-6)
    analysis_scale=max(.5,scale)
    b1=masked_blur(.9*analysis_scale); b2=masked_blur(3.2*analysis_scale); b3=masked_blur(12*analysis_scale)
    return Analysis(float(inside.mean()),float(np.median(y[core])),float(np.mean(y[core]>.75)),float(np.median(np.abs(y-b1)[core])),float(np.percentile(np.maximum(b2-b3,0)[core],90)))


def recommend(a, intensity=1.):
    """Absolute suggestions derived from Neutral, never stacked on a preset."""
    k=float(np.clip(intensity,0,1)); smooth=float(np.clip(1-a.fine_detail/.012,0,1))
    sheen=float(np.clip((a.local_peaks-.004)/.035,0,1))
    bright=float(np.clip(a.bright_fraction/.45,0,1))
    return replace(PRESETS['Neutral'], texture=round(k*(15+25*smooth),1), fine=round(k*(15+35*smooth),1), contrast=round(k*25*smooth,1), sheen=round(k*65*sheen,1), highlights=round(k*22*bright,1), organic=round(k*30*smooth,1))
