"""Sequential, cancellable batch processing. Never overwrite source or existing output."""
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Event
import numpy as np
from PIL import Image
from .image_io import read_image, output_image
from . import ai_skin, anatomy
from .skin import detect_skin
from .accelerated import Engine
from .analysis import analyze, recommend
from .engine import Settings

EXTENSIONS={'.png','.jpg','.jpeg','.webp','.tif','.tiff'}

@dataclass(frozen=True)
class BatchOptions:
    settings: Settings
    mode: str='Auto – All Skin'
    smart: bool=False
    intensity: float=.75
    cuda: bool=False
    mask_gpu: bool=False

@dataclass(frozen=True)
class Result:
    source: str
    output: str=''
    status: str='saved'
    detail: str=''


def discover(folder, output):
    folder,output=Path(folder).resolve(),Path(output).resolve()
    if not folder.is_dir(): raise ValueError('Input folder does not exist')
    if folder==output: raise ValueError('Choose a separate output folder')
    return sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS),key=lambda p:p.name.casefold())


def mask_for(image, options):
    if options.mode=='Global': return None,'Global'
    if options.mode in anatomy.MODES:
        masks,backend = ai_skin.map_faces(image,options.mask_gpu)
        mask = anatomy.select(masks,options.mode,image.size)
        if not mask.getbbox():
            raise ValueError('No mapped skin detected')
        return mask,backend
    if options.mode not in ('Auto – All Skin','Auto – Face Only'): raise ValueError('Unsupported batch mask mode')
    if ai_skin.ready():
        mask,backend=ai_skin.detect(image, options.mode=='Auto – Face Only',options.mask_gpu)
    elif options.mode=='Auto – Face Only':
        small=image.copy(); small.thumbnail((1000,1000)); m,count=detect_skin(np.asarray(small))
        if not count: raise ValueError('No face detected')
        mask=Image.fromarray(np.rint(m*255).astype('uint8')).resize(image.size,Image.Resampling.BILINEAR); backend='OpenCV'
    else: raise ValueError('All Skin requires installed AI model')
    if mask.size!=image.size or mask.mode!='L': raise ValueError('Invalid mask')
    if mask.getextrema()[1]==0: raise ValueError('No skin detected')
    return mask,backend


def save_unique(image, folder, stem):
    # Exclusive creation also protects against another application writing concurrently.
    for i in range(100000):
        path=folder/(stem+'_realism'+(f'_{i}' if i else '')+'.png')
        try: f=path.open('xb')
        except FileExistsError: continue
        try:
            with f: image.save(f,format='PNG')
        except BaseException:
            path.unlink(missing_ok=True); raise
        return path
    raise RuntimeError('No free output filename')


def report_rows(results):
    """Rows for a shareable report: file names only, since folders often contain the user name."""
    rows=[]
    for r in results:
        row=asdict(r)
        for field in ('source','output'):
            full=row[field]
            if not full: continue
            name=Path(full).name
            row['detail']=row['detail'].replace(repr(full)[1:-1],name).replace(full,name)
            row[field]=name
        rows.append(row)
    return rows


def run(folder, output, options, cancel=None, notify=lambda event:None):
    cancel=cancel if cancel is not None else Event()
    files=discover(folder,output); output=Path(output).resolve()
    if options.smart and options.mode=='Global': raise ValueError('Smart Adjust requires automatic skin mask')
    if not 0<=options.intensity<=1: raise ValueError('Invalid intensity')
    output.mkdir(parents=True,exist_ok=True)
    results=[]
    for i,p in enumerate(files):
        if cancel.is_set(): break
        notify(('progress',i,len(files),p.name))
        image=alpha=mask=eng=result=preview=pm=None
        try:
            image,alpha=read_image(p)
            mask,mask_backend=mask_for(image,options)
            if cancel.is_set(): break
            settings=options.settings
            if options.smart:
                preview=image.copy(); preview.thumbnail((1200,1200))
                pm=np.asarray(mask.resize(preview.size,Image.Resampling.BILINEAR),dtype=np.float32)/255
                settings=recommend(analyze(np.asarray(preview,dtype=np.float32)/255,pm,preview.width/image.width),options.intensity)
            eng=Engine(np.asarray(image,dtype=np.float32)/255,prefer_cuda=options.cuda)
            result=eng.render(settings,None if mask is None else np.asarray(mask,dtype=np.float32)/255)
            if cancel.is_set(): break
            dest=save_unique(output_image(result,alpha),output,p.stem)
            r=Result(str(p),str(dest),'saved',f'Mask: {mask_backend}; render: {eng.backend}'+(f'; fallback: {eng.cuda_error}' if eng.cuda_error else ''))
        except Exception as exc:
            r=Result(str(p),status='failed',detail=f'{type(exc).__name__}: {exc}')
        finally:
            # Release full-resolution buffers before loading the next image.
            image=alpha=mask=eng=result=preview=pm=None
        results.append(r); notify(('result',r))
    return results,len(files),cancel.is_set()
