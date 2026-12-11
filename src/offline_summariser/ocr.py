"""Optional OCR for images and video slides. Two light, fully local backends:

* "vision": Apple's Vision framework through pyobjc (macOS only; `make setup-ocr`, ~4 MB).
* "tesseract": the tesseract command, if it is on PATH.

`backend()` returns the first that works, or None; callers then say OCR is unavailable.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
from typing import Callable, Optional

Ocr = Callable[[str], str]


def _vision(path: str) -> str:
    import Quartz  # noqa: F401  (pyobjc; imported lazily so other platforms never need it)
    import Vision
    from Foundation import NSURL

    src = Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(path), None)
    if src is None:
        raise OSError("cannot open image %s" % path)
    img = Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)
    handler = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(img, None)
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLevel_(0)  # accurate
    req.setUsesLanguageCorrection_(True)
    ok, err = handler.performRequests_error_([req], None)
    if not ok:
        raise OSError("Vision OCR failed: %s" % err)
    rows = []
    for obs in req.results() or []:
        cands = obs.topCandidates_(1)
        if cands:
            box = obs.boundingBox()  # origin is bottom-left, in 0..1
            rows.append((-round(box.origin.y + box.size.height, 2), box.origin.x, str(cands[0].string())))
    return "\n".join(r[2] for r in sorted(rows))


def _tesseract(path: str) -> str:
    out = subprocess.run(["tesseract", path, "-", "--psm", "3"], capture_output=True, text=True)
    if out.returncode != 0:
        raise OSError("tesseract failed: %s" % out.stderr.strip()[:200])
    return out.stdout


def _vision_available() -> bool:
    return importlib.util.find_spec("Vision") is not None


def backend(prefer: str = "auto") -> Optional[tuple]:
    """(name, function) for the OCR backend to use, or None when none is installed."""
    found = []
    if _vision_available():
        found.append(("vision", _vision))
    if shutil.which("tesseract"):
        found.append(("tesseract", _tesseract))
    if prefer not in ("auto", "none"):
        found = [f for f in found if f[0] == prefer]
    if prefer == "none" or not found:
        return None
    return found[0]
