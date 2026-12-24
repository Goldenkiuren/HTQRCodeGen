"""Halftone QR codes.

Each QR module is split into a 3x3 grid of sub-modules. The center sub-module
carries the QR data bit; the other eight show the (dithered) image. Function
patterns (finders, timing, alignment, format/version info) are drawn solid so
scanners can still locate and orient the code.
"""
import numpy as np
import segno
from PIL import Image, ImageOps

from . import qart

SUB = 3  # sub-modules per module, per side
DITHER_METHODS = ("floyd-steinberg", "atkinson", "threshold")
FIT_MODES = ("crop", "pad", "stretch")
# Softest colorful dot strength (tint_margin) at which every sample still decodes, per error
# correction level: lower levels repair fewer misread modules, so they need stronger dots.
DEFAULT_TINT_MARGIN = {"l": 40, "m": 30, "q": 30, "h": 20}
_DATA_TYPES = {segno.consts.TYPE_DATA_DARK, segno.consts.TYPE_DATA_LIGHT}


class DataTooLongError(ValueError):
    """The data doesn't fit in any QR code at the chosen error correction level."""

    def __init__(self, error):
        self.error = error.upper()
        super().__init__(
            f"The data is too long for a QR code at error correction level {self.error}. "
            "Shorten it or choose a lower error correction level."
        )


def make_qr(data, error="h", min_version=6, mask=None):
    """Smallest QR code that fits `data`, but at least `min_version` (more modules = more image detail).

    `mask` (0-7) picks one of the eight standard data masks; None lets segno choose by the spec's rules.
    """
    try:
        needed = segno.make(data, error=error, micro=False, boost_error=False).version
    except segno.DataOverflowError as e:
        raise DataTooLongError(error) from e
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
    """Keep each pixel's hue but push its brightness below `dark_luma` (dark) or above `light_luma` (light).

    dark_luma / light_luma are numbers or per-pixel arrays (0-255).
    """
    rgb = rgb.astype(float)
    y = _luma(rgb)[..., None]
    dark_luma = np.asarray(dark_luma, dtype=float)[..., None] if np.ndim(dark_luma) else float(dark_luma)
    light_luma = np.asarray(light_luma, dtype=float)[..., None] if np.ndim(light_luma) else float(light_luma)
    darker = rgb * np.minimum(1.0, dark_luma / np.maximum(y, 1.0))
    t = np.clip((light_luma - y) / np.maximum(255.0 - y, 1.0), 0.0, 1.0)
    lighter = rgb + (255.0 - rgb) * t
    return np.where(dark[..., None], darker, lighter).round().astype(np.uint8)


def _box_mean(a, r):
    """Mean over a (2r+1) x (2r+1) window, edges padded by reflection."""
    p = np.pad(a, r, mode="reflect")
    c = np.cumsum(np.cumsum(p, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / (k * k)


def _adaptive_targets(picture_luma, dark, function, cell, detail, weight, margin):
    """Per-module brightness each data dot must reach so the module still reads right after blur.

    A blurred camera sees roughly  weight * dot + (1 - weight) * ring  at a module's center, where
    ring is the picture around the dot, and calls it dark if that is below the local average.
    Solve for the gentlest dot that clears the local average by `margin`.
    """
    n = dark.shape[0]
    blocks = picture_luma.reshape(n, cell, n, cell).transpose(0, 2, 1, 3)
    centers = blocks[:, :, detail:2 * detail, detail:2 * detail]
    ring = (blocks.sum(axis=(2, 3)) - centers.sum(axis=(2, 3))) / (cell * cell - detail * detail)
    # Local average as the camera sees it: modules as drawn, function patterns pure black/white.
    module_mean = np.where(function, np.where(dark, 0.0, 255.0), blocks.mean(axis=(2, 3)))
    local = _box_mean(module_mean, 2)
    dark_target = np.clip((local - margin - (1 - weight) * ring) / weight, 0, 255)
    light_target = np.clip((local + margin - (1 - weight) * ring) / weight, 0, 255)
    return dark_target, light_target


def generate(image, data, error="h", colorful=False, *, min_version=6, scale=4, detail=4, border=0,
             dither_method="threshold", fit="crop", autocontrast=True, brightness=0, optimize=True,
             color_dots="adaptive", dark_luma=40, light_luma=215, tint_weight=0.3, tint_margin=None):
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
    brightness  black-and-white mode only, -100 to 100: shifts the picture's gray levels before it is
                turned into black and white. Negative keeps more dark areas, positive more light ones
    optimize    fill the code's unused padding so its data modules agree with the picture where a
                wrong dot would be most visible (see qart.py). Same data, same error correction
    color_dots  colorful mode only. "adaptive": each data dot keeps the picture's hue and is darkened
                or lightened only as much as a blurred camera needs to read it, given the picture
                around it (`tint_weight`: dot's share of what the camera sees; `tint_margin`: 0-255
                safety margin; None picks DEFAULT_TINT_MARGIN for the error level).
                "tinted": fixed `dark_luma` / `light_luma` limits. "pure": black and white
    """
    if detail < 1 or scale % detail:
        raise ValueError(f"detail ({detail}) must be a positive divisor of scale ({scale})")
    if dither_method not in DITHER_METHODS:
        raise ValueError(f"Unknown dither method {dither_method!r}; expected one of {DITHER_METHODS}")
    if fit not in FIT_MODES:
        raise ValueError(f"Unknown fit mode {fit!r}; expected one of {FIT_MODES}")
    if tint_margin is None:
        tint_margin = DEFAULT_TINT_MARGIN[error.lower()]
    if color_dots not in ("adaptive", "tinted", "pure"):
        raise ValueError(f"Unknown color_dots {color_dots!r}; expected 'adaptive', 'tinted' or 'pure'")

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
        gray = np.clip(np.array(gray, dtype=int) + int(brightness), 0, 255).astype(np.uint8)
        base_dark = dither(gray, dither_method)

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
        if color_dots in ("adaptive", "tinted"):
            if color_dots == "adaptive":
                lo, hi = _adaptive_targets(_luma(base.astype(float)), dark, function, cell, detail,
                                           tint_weight, tint_margin)
                dark_luma, light_luma = np.kron(lo, expand)[dots_px], np.kron(hi, expand)[dots_px]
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
