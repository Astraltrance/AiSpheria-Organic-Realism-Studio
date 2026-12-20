"""Reproducible, synthetic Studio renderer benchmarks. Run on Windows."""
import argparse
import ctypes
import gc
import json
import platform
import time
import numpy as np
from organic_realism.engine import PRESETS
from organic_realism.accelerated import Engine


def private_bytes():
    class Counters(ctypes.Structure):
        _fields_ = [('cb',ctypes.c_uint32),('faults',ctypes.c_uint32),
                    ('sizes',ctypes.c_size_t*9)]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(counters),counters.cb):
        raise ctypes.WinError()
    return counters.sizes[8]


def profile(cuda, count):
    import torch
    if cuda and not torch.cuda.is_available():
        raise RuntimeError('CUDA required for CUDA runs')
    print(json.dumps(dict(python=platform.python_version(),torch=torch.__version__,
                          numpy=np.__version__,gpu=torch.cuda.get_device_name() if cuda else None)))
    if cuda:
        torch.cuda.init()
    groups = {}
    for i in range(-2,count):
        w,h = ((3840,2160),(5120,2880))[i%2] if count>=100 else (1200,800)
        name = ('Organic Ultra','Photographic Finish')[(i//2)%2]
        seed = 14000+i
        rgb = np.random.default_rng(seed).random((h,w,3),dtype=np.float32)
        if cuda:
            torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        engine = Engine(rgb,prefer_cuda=cuda)
        result = engine.render(PRESETS[name])
        ms = (time.perf_counter()-start)*1000
        if engine.backend != ('CUDA' if cuda else 'CPU'):
            raise RuntimeError(engine.cuda_error)
        if not np.isfinite(result).all():
            raise ValueError(seed)
        active = torch.cuda.memory_allocated() if cuda else 0
        peak = torch.cuda.max_memory_allocated() if cuda else 0
        del result, engine, rgb
        if count<100:
            gc.collect()
        if i>=0:
            row = dict(index=i,width=w,preset=name,seed=seed,ms=round(ms,2),
                       private=private_bytes(),active=active,peak=peak,
                       retained=torch.cuda.memory_allocated() if cuda else 0,
                       reserved=torch.cuda.memory_reserved() if cuda else 0)
            print(json.dumps(row),flush=True)
            groups.setdefault((w,name),[]).append(ms)
    for (width,preset),times in groups.items():
        print(json.dumps(dict(width=width,preset=preset,n=len(times),
                              p50=round(float(np.median(times)),2),
                              p95=round(float(np.percentile(times,95)),2))))


def parity(count):
    """Probe highlight and shadow extremes and record quantization differences."""
    import torch
    from organic_realism.accelerated import TensorRenderer
    if not torch.cuda.is_available():
        raise RuntimeError('Parity run requires CUDA')
    print(json.dumps(dict(python=platform.python_version(),torch=torch.__version__,
                          numpy=np.__version__,gpu=torch.cuda.get_device_name())))
    peak, rounded, failures = 0., 0, 0
    for seed in range(14000,14000+count):
        rng = np.random.default_rng(seed)
        x = rng.random((64,80,3),dtype=np.float32)
        x[:12] = 1
        x[-12:] = 0
        mask = rng.random(x.shape[:2],dtype=np.float32)
        engine = Engine(x)
        renderers = [TensorRenderer(engine,d) for d in ('cpu','cuda')]
        for name,settings in PRESETS.items():
            expected = engine.render(settings,mask)
            for renderer in renderers:
                actual = renderer.render(settings,mask)
                error = float(np.abs(expected-actual).max())
                peak = max(peak,error)
                diff = np.any(np.rint(expected*255)!=np.rint(actual*255),axis=2)
                bad = not np.isfinite(error) or error>2e-6
                if diff.any() or bad:
                    print(json.dumps(dict(seed=seed,preset=name,device=str(renderer.device),
                                          max_error=error,pixels=int(diff.sum()),
                                          first_yx=np.argwhere(diff)[:1].tolist())))
                rounded += int(diff.sum())
                failures += int(bad)
    print(json.dumps(dict(max_error=peak,rounded=rounded,failures=failures)))
    if failures:
        raise RuntimeError('Parity exceeded absolute tolerance 2e-6')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cuda',action='store_true')
    parser.add_argument('--count',type=int,default=20,help='100 or more alternates 4K and 5K')
    parser.add_argument('--parity',action='store_true',help='Compare NumPy, Torch CPU and CUDA')
    args = parser.parse_args()
    if args.count < 1:
        parser.error('count must be positive')
    if args.parity:
        parity(args.count)
    else:
        profile(args.cuda,args.count)
