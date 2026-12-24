from conftest import URL

from htqrcodegen import generate, scancheck


def test_check_and_rating(photo):
    result = scancheck.check(generate(photo, URL), URL)
    assert result["raw"] and result["paper"] and result["blur"] >= 1
    assert scancheck.rating(result)[0] in ("good", "fair")


def test_too_faint_dots_are_flagged(photo):
    faint = generate(photo, URL, colorful=True, tint_margin=0)
    assert scancheck.rating(scancheck.check(faint, URL))[0] == "fails"
