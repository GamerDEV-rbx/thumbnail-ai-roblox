"""Image helpers: exact output sizes without stretching, and reference loading."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps


def fit_exact(img: Image.Image, width: int, height: int, sharpen: float = 0.0) -> Image.Image:
    """Scale to cover (width, height) keeping the aspect ratio, then center-crop the excess.

    Never stretches: the scale factor is the same on both axes. Upscaling uses
    Lanczos plus an optional light unsharp mask; downscaling uses Lanczos with
    reducing_gap for clean supersampling.
    """
    img = img.convert("RGB")
    src_w, src_h = img.size
    if (src_w, src_h) == (width, height):
        return img
    scale = max(width / src_w, height / src_h)
    new_w = max(width, math.ceil(src_w * scale - 1e-6))
    new_h = max(height, math.ceil(src_h * scale - 1e-6))
    if scale < 1:
        resized = img.resize((new_w, new_h), Image.LANCZOS, reducing_gap=3.0)
    else:
        resized = img.resize((new_w, new_h), Image.LANCZOS)
        if sharpen > 0 and scale > 1.05:
            percent = int(40 + 120 * min(1.0, sharpen))
            resized = resized.filter(ImageFilter.UnsharpMask(radius=1.4, percent=percent, threshold=2))
    left = (new_w - width) // 2
    top = (new_h - height) // 2
    return resized.crop((left, top, left + width, top + height))


def load_reference(path: Path, max_pixels: int) -> Image.Image:
    """Open a reference image as RGB, flattening transparency and fitting it under max_pixels."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
            rgba = im.convert("RGBA")
            background = Image.new("RGBA", rgba.size, (128, 128, 128, 255))
            background.alpha_composite(rgba)
            img = background.convert("RGB")
        else:
            img = im.convert("RGB")
    w, h = img.size
    if w * h > max_pixels:
        scale = math.sqrt(max_pixels / (w * h))
        img = img.resize((max(16, int(w * scale)), max(16, int(h * scale))), Image.LANCZOS, reducing_gap=3.0)
    return img


def shrink_for_llm(img: Image.Image, max_side: int) -> Image.Image:
    w, h = img.size
    if max(w, h) <= max_side:
        return img
    scale = max_side / max(w, h)
    return img.resize((max(16, int(w * scale)), max(16, int(h * scale))), Image.LANCZOS, reducing_gap=3.0)


def remove_rounded_frame(img: Image.Image, max_frac: float = 0.14) -> tuple[Image.Image, int]:
    """Safety net for square art: the model sometimes draws an 'app icon' card with rounded light
    corners. If the four corners are flat near-white while the art is not, crop the frame away and
    scale back (Roblox applies its own mask, so the image must be full-bleed). Returns (image, px)."""
    import numpy as np

    a = np.asarray(img.convert("RGB")).astype(np.int16)
    h, w, _ = a.shape

    def light(y: int, x: int) -> bool:
        patch = a[max(0, y - 2):y + 3, max(0, x - 2):x + 3]
        return bool(patch.min() > 225 and (patch.max() - patch.min()) < 25)

    corners = [(1, 1), (1, w - 2), (h - 2, 1), (h - 2, w - 2)]
    if sum(light(y, x) for y, x in corners) < 3 or light(h // 2, w // 2):
        return img, 0
    k = 0
    for step in range(1, int(min(h, w) * max_frac)):
        if not any(light(y, x) for y, x in [(step, step), (step, w - 1 - step), (h - 1 - step, step), (h - 1 - step, w - 1 - step)]):
            k = step
            break
    if k == 0:
        return img, 0
    m = int(k * 1.25) + 2
    cropped = img.crop((m, m, w - m, h - m)).resize((w, h), Image.LANCZOS)
    return cropped, m
