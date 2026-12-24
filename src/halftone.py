"""Halftone QR codes.

Each QR module is split into a 3x3 grid of sub-modules. The center sub-module
carries the QR data bit; the other eight show the (dithered) image. Function
patterns (finders, timing, alignment, format/version info) are drawn solid so
scanners can still locate and orient the code.
"""
import numpy as np
import segno
from PIL import Image, ImageOps

from src import qart

SUB = 3  # sub-modules per module, per side
DITHER_METHODS = ("floyd-steinberg", "atkinson", "threshold")
FIT_MODES = ("crop", "pad", "stretch")
_DATA_TYPES = {segno.consts.TYPE_DATA_DARK, segno.consts.TYPE_DATA_LIGHT}


def make_qr(data, error="h", min_version=6, mask=None):
    """Smallest QR code that fits `data`, but at least `min_version` (more modules = more image detail).

    `mask` (0-7) picks one of the eight standard data masks; None lets segno choose by the spec's rules.
    """
    try:
        needed = segno.make(data, error=error, micro=False, boost_error=False).version
    except segno.DataOverflowError as e:
        raise ValueError(
            f"The data is too long for a QR code at error correction level {error.upper()}. "
            "Shorten it or choose a lower error correction level."
        ) from e
    version = min(max(needed, min_version), 40)
    return segno.make(data, error=error, version=version, mask=mask, micro=False, boost_error=False)


def _modules(qr):
    """(dark, function) boolean arrays, one entry per module, without quiet zone."""
    dark = np.array([list(row) for row in qr.matrix_iter(border=0)], dtype=bool)
    types = [list(row) for row in qr.matrix_iter(border=0, verbose=True)]
    function = np.array([[t not in _DATA_TYPES for t in row] for row in types], dtype=bool)
    return dark, function


def _prepare(image, size, fit):
    """RGB image of exactly size x size: orientation fixed, transparency on white, aspect handled by `fit`."""
    image = ImageOps.exif_transpose(image)
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
    image = image.convert("RGB")
    if fit == "crop":
        return ImageOps.fit(image, (size, size), Image.LANCZOS)
    if fit == "pad":
        return ImageOps.pad(image, (size, size), Image.LANCZOS, color="white")
    if fit == "stretch":
        return image.resize((size, size), Image.LANCZOS)
    raise ValueError(f"Unknown fit mode {fit!r}; expected one of {FIT_MODES}")


def _atkinson(gray):
    """Atkinson error diffusion: spreads only 3/4 of the error, which keeps contrast high."""
    h, w = gray.shape
    px = gray.astype(float).tolist()
    out = np.zeros((h, w), dtype=bool)
    spread = ((0, 1), (0, 2), (1, -1), (1, 0), (1, 1), (2, 0))
    for y in range(h):
        row = px[y]
        for x in range(w):
            old = row[x]
            new = 0.0 if old < 128 else 255.0
            out[y, x] = new == 0.0
            err = (old - new) / 8
            for dy, dx in spread:
                yy, xx = y + dy, x + dx
                if yy < h and 0 <= xx < w:
                    px[yy][xx] += err
    return out


def dither(gray, method="floyd-steinberg"):
    """Boolean 'dark' array from a grayscale uint8 array."""
    if method == "threshold":
        return gray < 128
    if method == "floyd-steinberg":
        return np.array(Image.fromarray(gray, "L").convert("1")) == 0
    if method == "atkinson":
        return _atkinson(gray)
    raise ValueError(f"Unknown dither method {method!r}; expected one of {DITHER_METHODS}")


def _luma(rgb):
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def _tinted(rgb, dark, dark_luma, light_luma):
    """Keep each pixel's hue but push its brightness below `dark_luma` (dark) or above `light_luma` (light)."""
    rgb = rgb.astype(float)
    y = _luma(rgb)[..., None]
    darker = rgb * np.minimum(1.0, dark_luma / np.maximum(y, 1.0))
    t = np.clip((light_luma - y) / np.maximum(255.0 - y, 1.0), 0.0, 1.0)
    lighter = rgb + (255.0 - rgb) * t
    return np.where(dark[..., None], darker, lighter).round().astype(np.uint8)


def generate(image, data, error="h", colorful=False, *, min_version=6, scale=4, detail=4, border=0,
             dither_method="threshold", fit="crop", autocontrast=True, optimize=True,
             color_dots="tinted", dark_luma=40, light_luma=215):
    """Build a halftone QR code.

    image       PIL image to embed
    data        text or URL to encode
    error       error correction level: "l", "m", "q" or "h"
    colorful    keep the image's colors instead of black-and-white dithering
    min_version smallest QR version to use; higher gives more image detail
    scale       output pixels per sub-module (each module is 3*scale pixels)
    detail      image pixels per sub-module side; must divide `scale`. Higher = finer image,
                while the data center always covers exactly one sub-module
    border      white margin (quiet zone) in modules. The QR spec asks for 4; 0 is fine when the
                code sits on a white page, use 4 on dark or busy backgrounds
    dither_method "threshold" (bold, default), "atkinson" or "floyd-steinberg" (more photographic)
    optimize    fill the code's unused padding so its data modules agree with the picture where a
                wrong dot would be most visible (see src/qart.py). Same data, same error correction
    color_dots  colorful mode only. "tinted": data dots keep the picture's hue, darkened below
                `dark_luma` or lightened above `light_luma` (0-255); "pure": black and white dots
    """
    if detail < 1 or scale % detail:
        raise ValueError(f"detail ({detail}) must be a positive divisor of scale ({scale})")
    if color_dots not in ("tinted", "pure"):
        raise ValueError(f"Unknown color_dots {color_dots!r}; expected 'tinted' or 'pure'")

    qr = make_qr(data, error, min_version)
    dark, function = _modules(qr)
    n = dark.shape[0]
    cell = SUB * detail  # image pixels per module side
    picture = _prepare(image, n * cell, fit)

    # What the picture alone looks like, before any QR data goes on top.
    if colorful:
        base = np.array(picture)
        base_dark = _luma(base.astype(float)) < 128
    else:
        gray = picture.convert("L")
        if autocontrast:
            gray = ImageOps.autocontrast(gray, cutoff=1)
        base_dark = dither(np.array(gray), dither_method)

    # Per-pixel masks: whether a pixel lies in its module's center sub-module.
    center = np.zeros((cell, cell), dtype=bool)
    center[detail:2 * detail, detail:2 * detail] = True
    center_px = np.tile(center, (n, n))

    if optimize:
        # Per module: the picture's value under the center, and how visible a dot of the other
        # value would be there, i.e. how much of the surrounding module agrees with that value.
        blocks = base_dark.reshape(n, cell, n, cell).transpose(0, 2, 1, 3)
        centers = blocks[:, :, detail:2 * detail, detail:2 * detail]
        target = centers.mean(axis=(2, 3)) >= 0.5
        ring_dark = (blocks.sum(axis=(2, 3)) - centers.sum(axis=(2, 3))) / (cell * cell - detail * detail)
        weight = np.where(target, ring_dark, 1 - ring_dark)
        dark, _ = qart.match_picture(data, error, qr.version, target, weight, function)

    expand = np.ones((cell, cell), dtype=bool)
    dark_px = np.kron(dark, expand).astype(bool)
    function_px = np.kron(function, expand).astype(bool)
    dots_px = center_px & ~function_px  # data dots; function patterns are drawn whole
    fixed = function_px | dots_px  # pixels that carry QR data

    if colorful:
        grid = base.copy()
        if color_dots == "tinted":
            grid[dots_px] = _tinted(base[dots_px], dark_px[dots_px], dark_luma, light_luma)
            grid[function_px] = np.where(dark_px[function_px][..., None], 0, 255)
        else:
            grid[fixed] = np.where(dark_px[fixed][..., None], 0, 255)
        mode, white = "RGB", (255, 255, 255)
    else:
        grid = base_dark.copy()
        grid[fixed] = dark_px[fixed]
        grid = np.where(grid, 0, 255).astype(np.uint8)
        mode, white = "L", 255

    result = Image.fromarray(grid, mode)
    if border:
        result = ImageOps.expand(result, border=border * cell, fill=white)
    factor = scale // detail
    if factor > 1:
        result = result.resize((result.width * factor, result.height * factor), Image.NEAREST)
    return result
