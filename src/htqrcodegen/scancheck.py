"""Check that a generated QR code scans, and how much camera blur it survives."""
import io

import zxingcpp
from PIL import Image, ImageFilter, ImageOps

BLUR_STEPS = [1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6]
NORM = 400  # symbols are resized to this before the blur test, so scores compare across sizes


def decodes(img, data):
    """True if the image decodes to exactly `data`."""
    return any(r.text == data for r in zxingcpp.read_barcodes(img.convert("L")))


def on_paper(img):
    return ImageOps.expand(img, border=max(img.width // 8, 16), fill="white")


def camera(img, sigma):
    """Roughly what a phone sees: resized, blurred, JPEG-compressed."""
    # Crop to the symbol itself (finder patterns sit in its corners) so module size is equal across versions.
    symbol = img.crop(img.convert("L").point(lambda v: 255 if v < 128 else 0).getbbox())
    cam = on_paper(symbol.resize((NORM, NORM), Image.BILINEAR)).filter(ImageFilter.GaussianBlur(sigma))
    buf = io.BytesIO()
    cam.save(buf, "JPEG", quality=40)
    return Image.open(buf)


def blur_score(img, data):
    """Largest blur (px at NORM size) the code still decodes under; 0 if it fails even the first step."""
    rgb = img.convert("RGB")
    survived = 0
    for sigma in BLUR_STEPS:
        if not decodes(camera(rgb, sigma), data):
            break
        survived = sigma
    return survived


def check(img, data):
    """{"raw": decodes as-is, "paper": decodes on a white margin, "blur": blur_score}."""
    rgb = img.convert("RGB")
    return {"raw": decodes(rgb, data), "paper": decodes(on_paper(rgb), data), "blur": blur_score(rgb, data)}


def rating(result):
    """Short human verdict for a check() result."""
    if not (result["raw"] or result["paper"]):
        return "fails", "Doesn't scan"
    if result["blur"] >= 1.5:
        return "good", "Scans well"
    if result["blur"] >= 1:
        return "fair", "Scans, but sensitive to blur"
    return "poor", "Scans only when sharp"
