# HTQRCodeGen

*[Leia em português](README.pt-BR.md)*

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![QR: segno + zxing-cpp](https://img.shields.io/badge/QR-segno%20%2B%20zxing--cpp-2E3440)](#how-it-works)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**HTQRCodeGen puts a picture inside a QR code that still scans, and checks that it does
before you save it.**

![HTQRCodeGen in use: a photo and a URL become a black-and-white QR code, the brightness is
adjusted, it switches to colorful, the dots are made too faint and the check turns red, then
the window switches to Portuguese and a second photo gets a Low error correction code](assets/demo.gif)

<sub>A real session with the app, captured frame by frame, with frame times set for viewing;
nothing is simulated. Photos: NASA (public domain) and Rachel Michetti / Pikolo Espresso Bar (CC0).</sub>

Every module of the QR code is split into a 3 × 3 grid. The center carries the data and the
other eight show the picture, so the code reads like a halftone print. The code's unused
padding is chosen so that the data agrees with the picture wherever it can, and in colorful
mode each dot keeps the picture's color, darkened or lightened only as much as a camera needs.
A desktop window shows a live preview, says whether the code scans and how much blur it
survives, and works in English or Portuguese.

Originally created in 2024 by Tiago Vier Preto, who wrote the original code, in a project with
Augusto Mattei Grohmann. Reworked in 2026 by Augusto Mattei Grohmann.

## Examples

Both codes in each row encode this repository's URL. Scan them.

![An astronaut photo and a coffee cup photo, each with its black-and-white and colorful QR code](assets/examples.png)

## Results

Measured with [tools/compare.py](tools/compare.py) on the 11 images in [samples/](samples)
(6 photos, 5 logos), encoding `https://example.com/htqrcodegen` at error correction level H.
Each code is decoded with zxing-cpp as is and on a white margin, then blurred step by step
(after resizing it to 400 px, with JPEG compression) until it stops decoding.

| | 2024 version | Now |
| :--- | :---: | :---: |
| Codes that decode | 22/22 | 22/22 |
| Output size | 246 px | 492 px |
| Blur survived, black-and-white | 1.36 px | **1.45 px** |
| Blur survived, colorful | **1.91 px** | 1.55 px (default) · 1.91 px (dot strength 40) |

- **Sharper and in proportion.** The picture now gets one pixel per output pixel (twice the
  old resolution), non-square pictures are cropped instead of stretched, and transparent logos
  sit on white.
- **Fewer dots fighting the picture.** Choosing the padding cuts the share of data dots that
  disagree with the picture from 49% to 42% of the modules at level H, with the same blur
  tolerance, and further at lower levels (32% at M, 26% at L).
- **Softer colorful dots, by choice.** The default colorful dots change the picture's colors
  about a third less than plain black and white dots, and still survive a little more blur
  than the black-and-white mode. The "Dot strength" slider trades softness back for robustness.
- **The data is exact.** All 56 round trips tried (7 kinds of text, from digits to emoji, at
  4 levels in both modes) decode to exactly what was encoded, and random damage breaks the
  optimized codes at the same point as standard ones: the error correction is untouched.

### Compared with other tools

Same images, level H, version 6:

| | Exact text | Blur, black-and-white | Blur, colorful |
| :--- | :---: | :---: | :---: |
| **HTQRCodeGen** | 11/11 | 1.45 px | 1.55 px (1.91 at dot strength 40) |
| [pyqart](https://github.com/7sDream/pyqart) 0.1.0 (QArt + halftone) | 0/11 | 1.27 px | 1.86 px |
| [amzqr](https://pypi.org/project/amzqr) 0.1.0 (picture behind the code) | 11/11 | 1.50 px | 1.91 px |

pyqart also chooses free bits to match the picture, but it takes them from digits appended to
the URL after a `#`, so its codes decode to something like `https://example.com/htqrcodegen#6138...`.
amzqr doesn't adapt the code to the picture; its black-and-white mode dithers the picture into
fine grain.

## How it works

```mermaid
flowchart LR
    A[Picture] --> B["Crop to a square<br/>12 px per module"]
    B --> C["Black-and-white: threshold<br/>Colorful: keep colors"]
    T[Text or URL] --> Q["QR code (segno)<br/>version 6 or larger"]
    C --> P["Solve the padding bits<br/>to match the picture"]
    Q --> P
    P --> D["Data dot in each<br/>module's center"]
    C --> D
    D --> S["Scan check<br/>zxing-cpp + blur test"]
```

1. **Halftone modules.** Each module is drawn as 3 × 3 sub-modules. The center one carries the
   data bit and the rest show the picture. Finder, timing and alignment patterns are drawn
   whole, so scanners can still find and orient the code. Version 6 (41 × 41 modules) is the
   smallest used, so pictures keep their detail; longer text gets a larger version.
2. **Padding that matches the picture.** A QR code has room for a fixed number of data
   codewords. After the message ends, the rest is padding that decoders skip. Every module of
   the finished code is a linear (XOR) combination of the message bits, error correction
   included, so the padding bits can be solved for, by Gaussian elimination over GF(2), to set
   chosen modules to chosen colors. Modules where a wrong dot would be most visible, in flat
   areas of the picture, are solved first, until the free bits run out. This is the idea behind
   Russ Cox's [QArt codes](https://research.swtch.com/qart); here only the padding changes, so
   the decoded text is exactly what you typed.
3. **Colorful dots.** A slightly blurred camera sees roughly `0.3 × dot + 0.7 × surroundings` at
   a module's center and compares it with the average brightness nearby. Each dot is darkened
   or lightened just enough to clear that average by a margin, keeping its hue. Where the
   picture already agrees, the dot barely changes. Lower error correction levels repair fewer
   misread modules, so their default margin is larger:

   | Level | L | M | Q | H |
   | :--- | :---: | :---: | :---: | :---: |
   | Default dot strength | 40 | 30 | 30 | 20 |

4. **Scan check.** Every preview is decoded with zxing-cpp, then blurred in steps until it
   fails. The result shows as "Scans well" (survives 1.5 px or more), "Scans, but sensitive to
   blur" (1 px), "Scans only when sharp", or "Doesn't scan".

## Getting started

### Requirements

- **Python 3.10+** with Tk, and [uv](https://github.com/astral-sh/uv) (or pip). On
  Debian/Ubuntu with the system Python, Tk comes from `sudo apt install python3-tk`.

### Install and run

```bash
git clone https://github.com/Goldenkiuren/HTQRCodeGen.git
cd HTQRCodeGen
uv sync                 # or: pip install -e .
uv run htqrcodegen      # add --lang pt for Portuguese
```

`python main.py` also works from the repository without installing, if the dependencies are.

### The window

- **Select Image** and type the text or URL. The preview updates as you change anything.
- **Error correction**: higher levels survive more damage; lower ones leave more padding to
  match the picture.
- **Image detail**: Fine shows the picture at twice the resolution of Normal.
- **Colorful** keeps the picture's colors. **White margin** adds the 4-module border the QR
  standard asks for; turn it on when the code goes on a dark or busy background.
- **Brightness** (black-and-white) moves the cutoff between black and white, for pictures that
  come out too light or too dark. **Dot strength** (colorful) trades softer dots for robustness.
- **Save as...** writes a PNG. The EN | PT switch changes the language; by default it follows
  the system's.

### From Python

```python
from PIL import Image
from htqrcodegen import generate

code = generate(Image.open("photo.jpg"), "https://example.com", colorful=True)
code.save("qrcode.png")
```

| Option | Default | |
| :--- | :--- | :--- |
| `error` | `"h"` | error correction level: `"l"`, `"m"`, `"q"` or `"h"` |
| `colorful` | `False` | keep the picture's colors |
| `border` | `0` | white margin in modules (the standard asks for 4) |
| `detail` | `4` | picture pixels per sub-module side: `1`, `2` or `4` |
| `brightness` | `0` | black-and-white only, -100 to 100 |
| `tint_margin` | by level | colorful dot strength, 0-255 (see the table above) |
| `color_dots` | `"adaptive"` | or `"pure"` for plain black and white dots |
| `dither_method` | `"threshold"` | or `"atkinson"` / `"floyd-steinberg"` for a grainier, photographic look |
| `optimize` | `True` | `False` keeps the standard padding |
| `min_version`, `scale`, `fit` | `6`, `4`, `"crop"` | smallest QR version, output pixels per sub-module, `"crop"` / `"pad"` / `"stretch"` |

`generate` raises `DataTooLongError` (a `ValueError`) when the text doesn't fit any QR code at
that level.

### Tests and comparisons

```bash
uv run pytest                                  # about 10 seconds
uv run python tools/compare.py before          # generate and score every sample
uv run python tools/compare.py after           # ...after a change
uv run python tools/compare.py vs before after # side-by-side sheet in samples/out/
```

## Project layout

```
src/htqrcodegen/
  halftone.py   picture + QR code -> halftone QR code (generate)
  qart.py       solving the padding bits to match the picture
  scancheck.py  decode and blur test, shared by the window and the comparisons
  window.py     the desktop window (htqrcodegen)
  i18n.py       English and Portuguese text
tests/          pytest suite
tools/          compare.py: score every sample and build comparison sheets
samples/        test pictures: photos/ and logos/
assets/         demo GIF and examples for this README
```

## Limitations

- **Checked with one decoder and simulated blur.** Everything here is measured with zxing-cpp,
  and phone cameras add tilt, glare and uneven light that the blur test doesn't model. Scan a code with a phone
  before printing it.
- **Non-standard padding.** The standard fills unused space with two fixed bytes; this project
  fills it with other bits. Decoders don't read past the end of the message, but a strict
  validator could flag it. `optimize=False` keeps the standard padding.
- **Looks against robustness.** Every dot that disagrees with the picture is visible, and
  softer dots scan less reliably. The defaults are the softest settings at which all the test
  images decode, not a guarantee for every picture.
- **segno internals.** `qart.py` builds symbols with segno's encoder functions, which aren't
  public API, so segno is pinned below 1.7.
- **PNG only.** There's no vector output for print yet.

## License

The source code is released under the [MIT License](LICENSE). The test pictures have their own
terms:

| Picture | Source and license |
|---|---|
| `samples/photos/astronaut.png` | NASA, public domain (via [scikit-image](https://scikit-image.org/)) |
| `samples/photos/coffee.png` | Rachel Michetti, courtesy of Pikolo Espresso Bar, CC0 (via scikit-image) |
| `samples/photos/camera.png` | Lav Varshney, CC0 (via scikit-image) |
| `samples/logos/*.png` | [Simple Icons](https://simpleicons.org/), CC0; the logos are trademarks of their owners, included only as test pictures |
| `samples/photos/car.png`, `cat.jpg`, `frog.png` | from the original 2024 repository |

Libraries: [segno](https://github.com/heuer/segno) (BSD 3-Clause),
[zxing-cpp](https://github.com/zxing-cpp/zxing-cpp) (Apache 2.0),
[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) (MIT),
[Pillow](https://python-pillow.org/) (MIT-CMU) and [NumPy](https://numpy.org/) (BSD 3-Clause).
