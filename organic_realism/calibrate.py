"""Local paired-reference measurements. No image uploads or file writes."""
import argparse
import json
import cv2
import numpy as np
from PIL import ImageOps
from organic_realism.engine import Engine, PRESETS
from organic_realism.image_io import open_image, output_image


def mask_scores(prediction, reference):
    if prediction.shape != reference.shape or prediction.ndim != 2:
        raise ValueError('Masks must be matching grayscale arrays')
    a, b = prediction >= 128, reference >= 128
    if not a.any() or not b.any():
        raise ValueError('Both masks must have foreground')
    def edge(m):
        return cv2.morphologyEx(m.astype('uint8'),cv2.MORPH_GRADIENT,np.ones((3,3),'uint8')) != 0
    ea, eb = edge(a), edge(b)
    if not ea.any() or not eb.any():
        raise ValueError('Both masks must have a boundary')
    def distance(x,y):
        return cv2.distanceTransform((~y).astype('uint8'),cv2.DIST_L2,5)[x].mean()
    return dict(iou=float((a & b).sum()/(a | b).sum()),
                mean_edge_px=float((distance(ea,eb)+distance(eb,ea))/2))


def compare(source, target, mask=None):
    if source.shape != target.shape or (mask is not None and mask.shape != source.shape[:2]):
        raise ValueError('Match image and mask dimensions before comparison')
    engine = Engine(source.astype(np.float32)/255)
    target = target.astype(np.int16)
    for name,settings in PRESETS.items():
        if not name.startswith('Affinity '):
            continue
        out = engine.render(settings,None if mask is None else mask.astype(np.float32)/255)
        diff = np.abs(np.asarray(output_image(out,None),dtype=np.int16)-target)
        row = dict(preset=name,mae=float(diff.mean()),p95=float(np.percentile(diff,95)))
        if mask is not None:
            for label,region in [('inside',mask>=128),('outside',mask<128)]:
                row[label] = float(diff[region].mean()) if region.any() else None
        yield row


def load(path,mode):
    with open_image(path) as im:
        return np.asarray(ImageOps.exif_transpose(im).convert(mode))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('reference')
    parser.add_argument('--mask')
    parser.add_argument('--masks',action='store_true',help='Compare two masks instead of RGB images')
    args = parser.parse_args()
    if args.masks:
        print(json.dumps(mask_scores(load(args.source,'L'),load(args.reference,'L'))))
    else:
        mask = load(args.mask,'L') if args.mask else None
        rows = compare(load(args.source,'RGB'),load(args.reference,'RGB'),mask)
        print(json.dumps(sorted(rows,key=lambda r:r['mae']),indent=2))
