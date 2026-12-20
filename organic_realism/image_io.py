"""Shared lossless output and source handling."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image, ImageOps


def read_image(path):
    with Image.open(path) as source:
        oriented = ImageOps.exif_transpose(source)
        alpha = None
        if 'A' in oriented.getbands() or 'transparency' in oriented.info:
            alpha = oriented.convert('RGBA').getchannel('A')
        return oriented.convert('RGB'), alpha


def output_image(rgb, alpha):
    image = Image.fromarray(np.rint(rgb * 255).astype('uint8'))
    if alpha is not None:
        image.putalpha(alpha)
    return image


def save_png(image, target, original):
    target = Path(target)
    if target.resolve() == original.resolve() or (target.exists() and target.samefile(original)):
        raise ValueError('Choose a different file from the original.')
    with NamedTemporaryFile(dir=target.parent, suffix='.tmp', delete=False) as handle:
        temp = Path(handle.name)
    try:
        image.save(temp, format='PNG')
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
