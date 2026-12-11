"""Rebuild the bundled samples from the texts in scripts/sample-src (macOS: needs say and ffmpeg).

    .venv/bin/python scripts/make-samples.py [all|talk|pdf|scan|video]

* samples/team-sync-talk.m4a   a fictional team meeting, spoken by `say`
* samples/garden-handbook.pdf  a fictional three-page handbook, written by offline_summariser.pdf
* samples/garden-handbook-scan.pdf  the same handbook as page images only, like a scan (pdftoppm + ffmpeg)
* samples/how-it-works.mp4     five slides (drawn with AppKit, which pyobjc provides) and `say` narration

Everything is synthetic, so the samples are free to share. The HTML sample is hand-written and
lives in samples/ directly.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts" / "sample-src"
OUT = ROOT / "samples"
sys.path.insert(0, str(ROOT / "src"))

from offline_summariser.pdf import write_image_pdf, write_pdf  # noqa: E402

W, H = 1280, 720
COLOURS = [(0.13, 0.27, 0.33), (0.36, 0.20, 0.38), (0.15, 0.36, 0.25), (0.45, 0.25, 0.12), (0.18, 0.22, 0.45)]


def run(*cmd: str) -> None:
    subprocess.run(cmd, check=True, capture_output=True)


def say(text: str, dest: Path) -> None:
    run("say", "-r", "170", "-o", str(dest), text)


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(out.stdout.strip())


def talk(tmp: Path) -> None:
    aiff = tmp / "talk.aiff"
    run("say", "-r", "175", "-o", str(aiff), "-f", str(SRC / "team-sync-talk.txt"))
    dest = OUT / "team-sync-talk.m4a"
    run(
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-i",
        str(aiff),
        "-ac",
        "1",
        "-ar",
        "22050",
        "-c:a",
        "aac",
        "-b:a",
        "40k",
        str(dest),
    )
    print("wrote", dest.relative_to(ROOT), "%.0fs" % duration(dest))


def pdf(_tmp: Path) -> None:
    pages, cur = [], []
    title = ""
    for line in (SRC / "garden-handbook.md").read_text().splitlines():
        if line.strip() == "---":
            pages.append(cur)
            cur = []
        elif line.startswith("## "):
            cur.append(("h2", line[3:]))
        elif line.startswith("# "):
            title = line[2:]
            cur.append(("h1", title))
        elif line.strip():
            cur.append(("p", line))
    pages.append(cur)
    dest = OUT / "garden-handbook.pdf"
    write_pdf(str(dest), pages, title=title)
    print("wrote", dest.relative_to(ROOT), "%d pages" % len(pages))


def scan(tmp: Path) -> None:
    """Each handbook page as a 150 dpi greyscale JPEG, so the PDF has no text layer at all."""
    src = OUT / "garden-handbook.pdf"
    jpegs = []
    for page in range(1, 4):
        png = tmp / ("scan-%d" % page)
        run(
            "pdftoppm",
            "-r",
            "150",
            "-gray",
            "-png",
            "-singlefile",
            "-f",
            str(page),
            "-l",
            str(page),
            str(src),
            str(png),
        )
        jpg = tmp / ("scan-%d.jpg" % page)
        run(
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(png) + ".png",
            "-vf",
            "format=gray,format=yuvj420p",
            "-q:v",
            "24",
            str(jpg),
        )
        jpegs.append(jpg.read_bytes())
    dest = OUT / "garden-handbook-scan.pdf"
    write_image_pdf(str(dest), jpegs)
    print("wrote", dest.relative_to(ROOT), "%d KB" % (dest.stat().st_size // 1024))


def slides() -> list:
    out, cur = [], None
    for line in (SRC / "slides-narration.txt").read_text().splitlines():
        if line.startswith("# "):
            cur = {"title": line[2:], "say": ""}
            out.append(cur)
        elif line.strip() and cur is not None:
            cur["say"] += line.strip() + " "
    return out


def draw_slide(path: Path, title: str, subtitle: str, colour) -> None:
    from AppKit import (
        NSBitmapImageRep,
        NSColor,
        NSDeviceRGBColorSpace,
        NSFont,
        NSFontAttributeName,
        NSForegroundColorAttributeName,
        NSGraphicsContext,
        NSMakeRect,
        NSPNGFileType,
        NSRectFill,
        NSString,
    )

    rep = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(  # noqa: E501
        None, W, H, 8, 4, True, False, NSDeviceRGBColorSpace, 0, 0
    )
    ctx = NSGraphicsContext.graphicsContextWithBitmapImageRep_(rep)
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.setCurrentContext_(ctx)
    NSColor.colorWithCalibratedRed_green_blue_alpha_(*colour, 1.0).set()
    NSRectFill(NSMakeRect(0, 0, W, H))
    white = NSColor.whiteColor()
    big = {NSFontAttributeName: NSFont.boldSystemFontOfSize_(68), NSForegroundColorAttributeName: white}
    small = {NSFontAttributeName: NSFont.systemFontOfSize_(34), NSForegroundColorAttributeName: white}
    NSString.stringWithString_(title).drawInRect_withAttributes_(NSMakeRect(90, H - 330, W - 180, 200), big)
    NSString.stringWithString_(subtitle).drawInRect_withAttributes_(NSMakeRect(90, 90, W - 180, 260), small)
    ctx.flushGraphics()
    NSGraphicsContext.restoreGraphicsState()
    rep.representationUsingType_properties_(NSPNGFileType, {}).writeToFile_atomically_(str(path), True)


def video(tmp: Path) -> None:
    parts = []
    for i, s in enumerate(slides()):
        png, aiff, mp4 = tmp / ("s%d.png" % i), tmp / ("s%d.aiff" % i), tmp / ("s%d.mp4" % i)
        first = s["say"].split(". ")[0].rstrip(".") + "."
        draw_slide(png, s["title"], first, COLOURS[i % len(COLOURS)])
        say(s["say"], aiff)
        secs = duration(aiff) + 1.0
        run(
            "ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "5", "-i", str(png), "-i", str(aiff),
            "-af", "apad", "-t", "%.2f" % secs, "-vf", "scale=960:540,format=yuv420p", "-r", "5",
            "-c:v", "libx264", "-crf", "30", "-tune", "stillimage", "-c:a", "aac", "-b:a", "40k",
            "-ac", "1", "-ar", "22050", str(mp4),
        )  # fmt: skip
        parts.append(mp4)
    listing = tmp / "parts.txt"
    listing.write_text("".join("file '%s'\n" % p for p in parts))
    dest = OUT / "how-it-works.mp4"
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(dest))
    print("wrote", dest.relative_to(ROOT), "%.0fs, %d slides" % (duration(dest), len(parts)))


def main(which: str = "all") -> None:
    OUT.mkdir(exist_ok=True)
    steps = {"talk": talk, "pdf": pdf, "scan": scan, "video": video}
    with tempfile.TemporaryDirectory(dir=ROOT / ".data") as tmp:
        for name, fn in steps.items():
            if which in ("all", name):
                fn(Path(tmp))


if __name__ == "__main__":
    main(*sys.argv[1:2])
