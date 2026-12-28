"""Shared lossless output and source handling."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image, ImageOps

FORMATS = ('PNG', 'JPEG', 'WEBP', 'TIFF')  # checked against file contents, not the extension
MAX_PIXELS = 80_000_000  # full-resolution rendering needs roughly 30 bytes per pixel or more


def open_image(path):
    """Open only expected formats, and reject oversized images before decoding them."""
    image = Image.open(path, formats=FORMATS)
    if image.width * image.height > MAX_PIXELS:
        size = image.width * image.height / 1e6
        image.close()
        raise ValueError(f'Image is {size:.0f} megapixels. The limit is {MAX_PIXELS / 1e6:.0f} megapixels.')
    return image


def read_mask(path):
    with open_image(path) as source:
        return source.convert('L')


def read_image(path):
    with open_image(path) as source:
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
