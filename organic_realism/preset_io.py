"""Validate portable JSON presets before modifying user data."""
import json, math
from .engine import Settings, PRESETS

def parse_presets(text, *, local=False):
    data=json.loads(text)
    if not isinstance(data,dict) or (not local and (not data or len(data)>200)):raise ValueError('Expected 1–200 named presets')
    result={}
    for name,params in data.items():
        if not name.strip() or len(name)>100 or name in PRESETS or name=='Custom':raise ValueError('Invalid or reserved preset name')
        if not isinstance(params,dict):raise ValueError('Expected settings object')
        s=Settings(**params)
        for k,v in vars(s).items():
            lo,hi=(.5,12) if k=='radius' else (.5,4) if k in ('grain_size','texture_scale') else (0,100)
            if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f'Invalid {k}')
        result[name]=s
    return result
