import numpy as np
import pytest
import segno
import zxingcpp
from conftest import URL
from PIL import Image, ImageOps
from segno import encoder

from htqrcodegen import halftone, qart


@pytest.mark.parametrize("level", ["l", "m", "q", "h"])
@pytest.mark.parametrize("mask", [0, 5])
def test_rebuilt_symbol_matches_segno(level, mask):
    bits, _ = qart.message_bits(URL, encoder.normalize_errorlevel(level), 6)
    ours = qart.build_matrix(bits, 6, encoder.normalize_errorlevel(level), mask)
    ref = segno.make(URL, error=level, version=6, mask=mask, micro=False, boost_error=False)
    assert (ours == np.array([list(r) for r in ref.matrix_iter(border=0)])).all()


@pytest.mark.parametrize("level", ["l", "h"])
def test_matches_more_than_chance_and_still_decodes(level):
    qr = halftone.make_qr(URL, level, 6)
    _, function = halftone._modules(qr)
    rng = np.random.default_rng(0)
    target, weight = rng.random((41, 41)) < 0.5, rng.random((41, 41))
    dark, _ = qart.match_picture(URL, level, qr.version, target, weight, function)
    assert (dark == target)[~function].mean() > 0.55
    img = Image.fromarray(np.where(dark, 0, 255).astype(np.uint8)).resize((328, 328), Image.NEAREST)
    assert [r.text for r in zxingcpp.read_barcodes(ImageOps.expand(img, 32, fill=255))] == [URL]
