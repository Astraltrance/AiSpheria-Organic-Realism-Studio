"""Run from the Studio directory: python -m organic_realism.diagnostics."""
import sys, time, statistics, platform
import numpy as np
import cv2
from .engine import Engine as CPU, PRESETS
from .accelerated import Engine
from . import ai_skin

def main():
    print('Studio 0.13.2 | Python',sys.version.split()[0],platform.platform())
    print('NumPy',np.__version__,'OpenCV',cv2.__version__,'AI ready:',ai_skin.ready())
    if ai_skin.ready():
        try: print('MediaPipe:',ai_skin.run_command([ai_skin.PYTHON,'-c','import mediapipe; print(mediapipe.__version__)'],timeout=30))
        except Exception as exc: print('AI environment error:',exc)
    try:
        import torch
        print('PyTorch:',torch.__version__,'CUDA build:',torch.version.cuda,'available:',torch.cuda.is_available())
        if torch.cuda.is_available(): print('GPU:',torch.cuda.get_device_name(0))
    except Exception as exc: print('PyTorch unavailable:',exc)
    x=np.random.default_rng(42).random((1024,1024,3),dtype=np.float32)
    mask=np.zeros(x.shape[:2],np.float32); mask[:,256:768]=.8
    s=PRESETS['Organic Ultra']; cpu=CPU(x); gpu=Engine(x,prefer_cuda=True)
    expected=cpu.render(s,mask); actual=gpu.render(s,mask)
    error=float(np.max(np.abs(expected-actual))); print('Actual backend:',gpu.backend,'max error:',error)
    if gpu.cuda_error: print('Fallback reason:',gpu.cuda_error)
    if error>2e-6: raise RuntimeError('CPU/CUDA parity check failed')
    for name,e in [('CPU',cpu),(gpu.backend+' (requested CUDA)',gpu)]:
        timings=[]
        for _ in range(5):
            start=time.perf_counter(); e.render(s,mask); timings.append((time.perf_counter()-start)*1000)
        print(name,'warm render median ms:',round(statistics.median(timings),2))
    return 0 if gpu.backend=='CUDA' else 2

if __name__=='__main__': sys.exit(main())
