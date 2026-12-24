"""Generate halftone QR codes for every sample image, check that they decode,
and build a labeled contact sheet.

    .venv/bin/python tools/compare.py before
    .venv/bin/python tools/compare.py after
    .venv/bin/python tools/compare.py vs before after   # side-by-side of two runs

Outputs go to samples/out/<label>/ and samples/out/<label>.png.
"""
import json
import pathlib
import sys
import time

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from htqrcodegen import halftone, scancheck  # noqa: E402

DATA = "https://example.com/htqrcodegen"
ERROR = "h"
SAMPLES = sorted((ROOT / "samples").glob("*/*.*"))
SAMPLES = [p for p in SAMPLES if p.parent.name in {"photos", "logos"}]
MODES = [("bw", False), ("color", True)]
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def build(img, colorful):
    return halftone.generate(img, DATA, error=ERROR, colorful=colorful)


def checks_for(img):
    return scancheck.check(img, DATA)


def main(label):
    out_dir = ROOT / "samples" / "out" / label
    out_dir.mkdir(parents=True, exist_ok=True)
    report, tiles = [], []
    for path in SAMPLES:
        src = Image.open(path)
        row = [(path.stem, src.convert("RGB"), None)]
        for mode, colorful in MODES:
            t0 = time.perf_counter()
            try:
                result = build(src, colorful)
                err = None
            except Exception as e:  # keep going so one failure doesn't hide the rest
                result, err = None, f"{type(e).__name__}: {e}"
            ms = (time.perf_counter() - t0) * 1000
            checks = {}
            if result is not None:
                result.save(out_dir / f"{path.stem}_{mode}.png")
                checks = checks_for(result)
            report.append({"image": path.stem, "mode": mode, "size": result.size if result else None,
                           "ms": round(ms), "error": err, **checks})
            row.append((mode, result, checks))
        tiles.append(row)
    (out_dir / "report.json").write_text(json.dumps(report, indent=2))
    sheet(tiles, ROOT / "samples" / "out" / f"{label}.png", label)
    print_table(report, label)


def sheet(rows, dest, label):
    cell, pad, cap = 260, 12, 34
    font = ImageFont.truetype(FONT, 14)
    cols = max(len(r) for r in rows)
    w = cols * (cell + pad) + pad
    h = len(rows) * (cell + cap + pad) + pad + 30
    canvas = Image.new("RGB", (w, h), "#eeeeee")
    d = ImageDraw.Draw(canvas)
    title = f"{label}  —  raw / on paper decode, max blur survived (px @400)"
    d.text((pad, 8), title, fill="black", font=ImageFont.truetype(FONT, 18))
    for r, row in enumerate(rows):
        for c, (name, im, checks) in enumerate(row):
            x = pad + c * (cell + pad)
            y = 40 + r * (cell + cap + pad)
            if im is not None:
                thumb = im.convert("RGB").copy()
                thumb.thumbnail((cell, cell), Image.NEAREST if checks is not None else Image.LANCZOS)
                canvas.paste(thumb, (x + (cell - thumb.width) // 2, y + (cell - thumb.height) // 2))
            else:
                d.text((x + 8, y + cell // 2), "FAILED", fill="red", font=font)
            text = name
            if checks:
                text += "  " + " ".join(("✓" if checks[k] else "✗") for k in ("raw", "paper"))
                text += f"  blur {checks['blur']}   {im.width}px"
            color = "black" if checks is None or (checks["raw"] and checks["paper"]) else "#b00020"
            d.text((x, y + cell + 6), text, fill=color, font=font)
    canvas.save(dest)


def print_table(report, label):
    print(f"\n== {label} ==")
    print(f"{'image':<11}{'mode':<7}{'px':>6}{'ms':>6}   raw paper  blur")
    for r in report:
        if r["error"]:
            print(f"{r['image']:<11}{r['mode']:<7}  ERROR {r['error']}")
            continue
        flags = "  ".join(f"{'ok' if r[k] else '--':>4}" for k in ("raw", "paper"))
        print(f"{r['image']:<11}{r['mode']:<7}{r['size'][0]:>6}{r['ms']:>6}  {flags}  {r['blur']:>4}")
    ok = [r for r in report if not r["error"]]
    for k in ("raw", "paper"):
        print(f"  {k:>6}: {sum(1 for r in ok if r[k])}/{len(report)} decode")
    for mode, _ in MODES:
        b = [r["blur"] for r in ok if r["mode"] == mode]
        print(f"  blur ({mode}): mean {sum(b) / len(b):.2f}px, min {min(b)}px")


def versus(a, b):
    """One row per sample: source, then bw and color for run a and run b, with blur scores."""
    reports = {lbl: {(r["image"], r["mode"]): r for r in json.loads(
        (ROOT / "samples" / "out" / lbl / "report.json").read_text())} for lbl in (a, b)}
    rows = []
    for path in SAMPLES:
        row = [(path.stem, Image.open(path).convert("RGB"), None)]
        for lbl in (a, b):
            for mode, _ in MODES:
                f = ROOT / "samples" / "out" / lbl / f"{path.stem}_{mode}.png"
                r = reports[lbl].get((path.stem, mode))
                checks = {k: r[k] for k in ("raw", "paper", "blur")} if r and not r["error"] else None
                row.append((f"{lbl} {mode}", Image.open(f) if f.exists() else None, checks))
        rows.append(row)
    sheet(rows, ROOT / "samples" / "out" / f"{a}_vs_{b}.png", f"{a} vs {b}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "vs":
        versus(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else "run")
