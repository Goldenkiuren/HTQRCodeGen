import numpy as np
import pytest
import zxingcpp
from conftest import URL
from PIL import Image

from htqrcodegen import DataTooLongError, generate


def decoded(img):
    return [r.text for r in zxingcpp.read_barcodes(img.convert("L"))]


@pytest.mark.parametrize("colorful", [False, True])
@pytest.mark.parametrize("error", ["l", "m", "q", "h"])
def test_decodes_to_exact_data(photo, colorful, error):
    assert decoded(generate(photo, URL, error=error, colorful=colorful)) == [URL]


@pytest.mark.parametrize("text", ["0123456789012345", "HELLO WORLD 42", "café ☕ — naïve", "a" * 120,
                                  "WIFI:T:WPA;S:MyNetwork;P:pa55word;;"])
def test_decodes_varied_content(photo, text):
    assert decoded(generate(photo, text)) == [text]


def test_long_data_uses_a_bigger_version(photo):
    long_url = "https://example.com/" + "x" * 150
    img = generate(photo, long_url)
    assert img.width > generate(photo, URL).width
    assert decoded(img) == [long_url]


def test_too_long_raises(photo):
    with pytest.raises(DataTooLongError) as info:
        generate(photo, "x" * 5000)
    assert info.value.error == "H"


def test_size_border_and_detail(photo):
    assert generate(photo, URL).size == (492, 492)            # version 6: 41 modules x 12 px
    assert generate(photo, URL, border=4).size == (588, 588)  # plus 4 modules each side
    assert generate(photo, URL, detail=2).size == (492, 492)


def test_transparent_background_counts_as_white(logo):
    rgba = np.array(logo.convert("RGBA"))
    rgba[(rgba[..., :3] == 255).all(-1)] = (0, 0, 0, 0)
    with_alpha = generate(Image.fromarray(rgba), URL)
    assert (np.array(with_alpha) == np.array(generate(logo, URL))).all()


def test_finder_patterns_stay_pure_in_color(photo):
    finder = np.array(generate(photo, URL, colorful=True))[:7 * 12, :7 * 12].reshape(-1, 3)
    assert {tuple(int(v) for v in c) for c in finder} <= {(0, 0, 0), (255, 255, 255)}


def test_brightness_shifts_black_and_white(photo):
    white = [(np.array(generate(photo, URL, brightness=b)) > 128).mean() for b in (-60, 0, 60)]
    assert white[0] < white[1] < white[2]


def test_optimize_reduces_dots(logo):
    """Padding chosen to match the picture leaves fewer centers that fight it."""
    def dots(img):
        a = np.array(img) < 128
        centers = a[6::12, 6::12]  # one pixel inside each module's center sub-module
        picture = a[1::12, 1::12]  # one pixel of each module's ring
        return int((centers != picture).sum())
    assert dots(generate(logo, URL)) < dots(generate(logo, URL, optimize=False))


@pytest.mark.parametrize("bad", [dict(detail=3), dict(fit="zoom"), dict(dither_method="ordered"),
                                 dict(color_dots="neon")])
def test_rejects_bad_settings(photo, bad):
    with pytest.raises(ValueError):
        generate(photo, URL, colorful=True, **bad)
