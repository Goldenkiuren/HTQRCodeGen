import pytest

from htqrcodegen import i18n


def keys(d, prefix=""):
    out = set()
    for k, v in d.items():
        out.add(f"{prefix}{k}")
        if isinstance(v, dict):
            out |= keys(v, f"{prefix}{k}.")
    return out


def test_languages_have_the_same_keys():
    assert keys(i18n.STRINGS["en"]) == keys(i18n.STRINGS["pt"])


@pytest.mark.parametrize("env, expected", [
    ({"LANG": "pt_BR.UTF-8"}, "pt"), ({"LANG": "en_US.UTF-8"}, "en"),
    ({"LANGUAGE": "pt_BR:en", "LANG": "en_US.UTF-8"}, "pt"), ({}, "en"),
])
def test_system_language(monkeypatch, env, expected):
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        monkeypatch.delenv(var, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    assert i18n.system_language() == expected


def test_number_format():
    assert i18n.number(1.5, "en") == "1.5" and i18n.number(1.5, "pt") == "1,5"
