"""Facial masks in inference coordinates. No face identity data is persisted."""
import cv2
import numpy as np
from PIL import Image

MODES = ('Protected face', 'Forehead', 'Cheeks', 'Nose', 'Chin')
OVAL = [10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,
        148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109]
FEATURES = [
    [33,160,158,133,153,144,159,145],
    [263,387,385,362,380,373,386,374],
    [70,63,105,66,107,55,65,52,53,46],
    [300,293,334,296,336,285,295,282,283,276],
    [61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146],
]
REGIONS = {
    'Forehead': [[21,54,103,67,109,10,338,297,332,284,251,300,293,334,296,336,9,107,66,105,63,70]],
    'Cheeks': [[234,33,145,133,129,98,61,146,172,132,93],
               [454,263,374,362,358,327,291,375,397,361,323]],
    'Nose': [[168,193,122,129,98,97,2,326,327,358,351,417]],
    'Chin': [[61,91,181,17,405,321,291,365,379,378,400,377,152,148,176,149,150,136]],
}


def build_masks(labels, faces):
    """Intersect face skin with landmark polygons and feather inward only."""
    h,w = labels.shape
    masks = {mode: np.zeros((h,w),np.uint8) for mode in MODES}
    excluded = np.zeros_like(labels,dtype=np.uint8)
    for face in faces:
        xy = np.asarray(face,dtype=np.float32)
        if xy.shape not in ((468,2),(478,2)) or not np.isfinite(xy).all() or np.abs(xy).max()>3:
            continue
        points = np.rint(xy * (w,h)).astype(np.int32)
        span = float(np.linalg.norm(points[33]-points[263]))
        if span < 24:
            continue
        oval = np.zeros_like(excluded)
        cv2.fillPoly(oval,[points[OVAL]],255)
        holes = np.zeros_like(oval)
        for indices in FEATURES:
            cv2.fillConvexPoly(holes,cv2.convexHull(points[indices]),255)
        radius = max(2,round(span*.035))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*radius+1,)*2)
        holes = cv2.dilate(holes,kernel)
        excluded |= holes
        oval[(labels!=3) | (holes!=0)] = 0
        for mode,mask in masks.items():
            region = oval.copy()
            if mode in REGIONS:
                selection = np.zeros_like(oval)
                for polygon in REGIONS[mode]:
                    cv2.fillPoly(selection,[points[polygon]],255)
                region &= selection
            distance = cv2.distanceTransform(region,cv2.DIST_L2,3)
            weight = np.minimum(distance/max(2,span*.034),1)
            weight = weight*weight*(3-2*weight)
            np.maximum(mask,np.rint(weight*255).astype('uint8'),out=mask)
    for mask in masks.values():
        mask[excluded!=0] = 0
    return masks


def select(masks, mode, size):
    return Image.fromarray(masks[mode]).resize(size,Image.Resampling.BILINEAR)
