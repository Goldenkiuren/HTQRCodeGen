import pathlib

import pytest
from PIL import Image

SAMPLES = pathlib.Path(__file__).resolve().parent.parent / "samples"
URL = "https://example.com/htqrcodegen"


@pytest.fixture(scope="session")
def photo():
    return Image.open(SAMPLES / "photos" / "astronaut.png")


@pytest.fixture(scope="session")
def logo():
    return Image.open(SAMPLES / "logos" / "github.png")
