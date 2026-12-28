"""Optional MediaPipe worker. Isolated environment protects the Studio OpenCV installation."""
from pathlib import Path
import json
import hashlib, os, subprocess, sys, tempfile, urllib.request

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / '.ai_venv'
MODEL = ROOT / 'models' / 'selfie_multiclass_256x256.tflite'
URL = 'https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_multiclass_256x256/float32/1/selfie_multiclass_256x256.tflite'
SHA256 = 'c6748b1253a99067ef71f7e26ca71096cd449baefa8f101900ea23016507e0e0'
PYTHON = ENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
READY = ENV / 'studio-ai-ready'


FACE_MODEL = ROOT / 'models' / 'face_landmarker.task'
FACE_URL = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
FACE_HASH = '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'


def install_face_model():
    MODEL.parent.mkdir(exist_ok=True)
    if FACE_MODEL.exists() and hashlib.sha256(FACE_MODEL.read_bytes()).hexdigest() == FACE_HASH:
        return
    with urllib.request.urlopen(FACE_URL,timeout=60) as response:
        data = response.read(8_000_001)
    if hashlib.sha256(data).hexdigest() != FACE_HASH:
        raise RuntimeError('Face model checksum mismatch')
    with tempfile.NamedTemporaryFile(dir=MODEL.parent,delete=False) as handle:
        temp = Path(handle.name)
    try:
        temp.write_bytes(data)
        temp.replace(FACE_MODEL)
    finally:
        temp.unlink(missing_ok=True)


def ready():
    return PYTHON.is_file() and MODEL.is_file() and READY.is_file()


def run_command(args, timeout=600):
    result = subprocess.run([str(x) for x in args], capture_output=True, text=True, timeout=timeout,
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or 'Worker failed')[-2000:])
    return result.stdout.strip()


def requirements():
    from organic_realism.ai_requirements import LOCK
    return LOCK


def install_packages():
    with tempfile.TemporaryDirectory(prefix='studio-ai-') as folder:
        lock = Path(folder)/'requirements.txt'
        lock.write_text(requirements(), encoding='utf-8')
        run_command([PYTHON, '-m', 'pip', 'install', '--require-hashes', '-r', lock])


def check_model(model, digest):
    if hashlib.sha256(model.read_bytes()).hexdigest() != digest:
        raise RuntimeError('Model checksum mismatch. Repair AI before continuing.')


def setup():
    READY.unlink(missing_ok=True)
    if not PYTHON.is_file():
        run_command([sys.executable, '-m', 'venv', ENV])
    install_packages()
    MODEL.parent.mkdir(exist_ok=True)
    if not MODEL.exists() or hashlib.sha256(MODEL.read_bytes()).hexdigest() != SHA256:
        tmp = MODEL.with_suffix('.download')
        try:
            with urllib.request.urlopen(URL, timeout=60) as response:
                data = response.read(20_000_001)
            if hashlib.sha256(data).hexdigest() != SHA256:
                raise RuntimeError('Model checksum mismatch; download rejected')
            tmp.write_bytes(data); tmp.replace(MODEL)
        finally:
            tmp.unlink(missing_ok=True)
    # Smoke test actual inference before marking installation ready.
    run_command([PYTHON, __file__, 'check', MODEL], timeout=120)
    READY.write_text('1', encoding='ascii')
    install_face_model()


def normalize_labels(labels):
    import numpy as np
    a = np.asarray(labels)
    if a.ndim == 3 and a.shape[-1] == 1: a = a[..., 0]
    if a.ndim != 2 or not a.size or a.dtype.kind not in "ui" or a.min() < 0 or a.max() > 5:
        raise ValueError('Unexpected six-class segmentation output')
    return a

def skin_from_labels(labels, face_only=False):
    a = normalize_labels(labels)
    return ((a == 3) | ((a == 2) & (not face_only))).astype('uint8') * 255


def inference(image_path, output_path, model_path, gpu=False):
    import mediapipe as mp
    import numpy as np
    from PIL import Image, ImageFilter
    vision, BaseOptions = mp.tasks.vision, mp.tasks.BaseOptions
    rgb = np.asarray(Image.open(image_path).convert('RGB')).copy()
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    errors = []
    for device in (['GPU', 'CPU'] if gpu else ['CPU']):
        try:
            delegate = getattr(BaseOptions.Delegate, device)
            opts = vision.ImageSegmenterOptions(base_options=BaseOptions(model_asset_path=str(model_path), delegate=delegate),
                running_mode=vision.RunningMode.IMAGE, output_category_mask=True, output_confidence_masks=False)
            with vision.ImageSegmenter.create_from_options(opts) as segmenter:
                labels = segmenter.segment(image).category_mask.numpy_view().copy()
                labels = normalize_labels(labels)  # includes Claude compatibility fix
            skin_from_labels(labels)  # validate model output
            Image.fromarray(labels.astype('uint8')).save(output_path)
            return device
        except Exception as exc:
            errors.append(f'{device}: {exc}')
    raise RuntimeError('; '.join(errors))


def detect(image, face_only=False, gpu=False):
    """Returns a PIL L mask at input resolution and actual backend. No network."""
    from PIL import Image, ImageFilter
    import numpy as np
    if not ready():
        raise RuntimeError('Install AI skin model first')
    check_model(MODEL, SHA256)
    with tempfile.TemporaryDirectory(prefix='studio-mask-') as d:
        src, dst = Path(d)/'input.png', Path(d)/'labels.png'
        small = image.copy(); small.thumbnail((1024,1024)); small.save(src)
        args = [PYTHON, __file__, 'infer', src, dst, MODEL]
        if gpu: args.append('gpu')
        try:
            backend = run_command(args, timeout=120)
        except Exception:
            if not gpu: raise
            backend = run_command(args[:-1], timeout=120)
        with Image.open(dst) as labels:
            mask = Image.fromarray(skin_from_labels(np.asarray(labels), face_only))
        mask = mask.resize(image.size, Image.Resampling.BILINEAR)
        return mask.filter(ImageFilter.GaussianBlur(max(.5, max(image.size)/1000))), backend.splitlines()[-1]


def landmarks(source, destination, model):
    import mediapipe as mp
    vision = mp.tasks.vision
    opts = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)), num_faces=5)
    with vision.FaceLandmarker.create_from_options(opts) as detector:
        faces = detector.detect(mp.Image.create_from_file(str(source))).face_landmarks
        coords = [[[point.x,point.y] for point in face] for face in faces]
    Path(destination).write_text(json.dumps(coords), encoding='utf-8')


def map_faces(image, gpu=False):
    from PIL import Image
    import numpy as np
    from .anatomy import build_masks
    if not ready() or not FACE_MODEL.is_file():
        raise RuntimeError('Use Mask Tools → Install / repair AI to install both models.')
    for model,digest in ((MODEL,SHA256),(FACE_MODEL,FACE_HASH)):
        check_model(model, digest)
    with tempfile.TemporaryDirectory(prefix='studio-map-') as folder:
        src,dst,points = [Path(folder)/name for name in ('input.png','labels.png','points.json')]
        small = image.copy()
        small.thumbnail((1024,1024))
        small.save(src)
        backend = run_command([PYTHON,__file__,'map',src,dst,MODEL,points,FACE_MODEL,
                               'gpu' if gpu else 'cpu'],timeout=120)
        with Image.open(dst) as raw:
            labels = normalize_labels(np.asarray(raw))
            if raw.size != small.size:
                raise ValueError('Segmentation size mismatch')
            masks = build_masks(labels,json.loads(points.read_text(encoding='utf-8')))
        return masks,backend.splitlines()[-1]+' skin / CPU landmarks'


if __name__ == '__main__':
    from PIL import Image
    if sys.argv[1] == 'check':
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d)/'input.png', Path(d)/'labels.png'
            Image.new('RGB',(256,256),'gray').save(src)
            print(inference(src,dst,sys.argv[2]))
    elif sys.argv[1] == 'map':
        backend = inference(*sys.argv[2:5],gpu=sys.argv[7]=='gpu')
        landmarks(sys.argv[2],sys.argv[5],sys.argv[6])
        print(backend)
    elif sys.argv[1] == 'infer':
        print(inference(*sys.argv[2:5],gpu=len(sys.argv)>5 and sys.argv[5]=='gpu'))
