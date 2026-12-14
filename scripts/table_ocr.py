"""Local table OCR helper (rapidocr-onnxruntime): read yearbook table images into rows.

Used only to READ official table images; never to infer or fabricate values.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image
from rapidocr_onnxruntime import RapidOCR

_engine: RapidOCR | None = None


def engine() -> RapidOCR:
    global _engine
    if _engine is None:
        _engine = RapidOCR()
    return _engine


def blocks(path: str | Path) -> list[dict]:
    """Return OCR blocks with normalised coordinates (x,y in 0..1, y measured from top)."""
    path = Path(path)
    with Image.open(path) as im:
        w, h = im.size
    result, _ = engine()(str(path))
    out = []
    for box, text, conf in result or []:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        out.append({
            'text': text.strip(),
            'confidence': round(float(conf), 4),
            'x': round(sum(xs) / len(xs) / w, 5),
            'y': round(sum(ys) / len(ys) / h, 5),
            'x0': round(min(xs) / w, 5),
            'x1': round(max(xs) / w, 5),
            'y0': round(min(ys) / h, 5),
            'y1': round(max(ys) / h, 5),
            'file': str(path),
        })
    return out


def rows(bl: list[dict], tol: float = 0.008) -> list[list[dict]]:
    """Cluster blocks into table rows by vertical centre."""
    ordered = sorted(bl, key=lambda b: b['y'])
    groups: list[list[dict]] = []
    for b in ordered:
        if groups and abs(b['y'] - groups[-1][0]['y']) < tol:
            groups[-1].append(b)
        else:
            groups.append([b])
    return [sorted(g, key=lambda b: b['x']) for g in groups]


def dump(path: str | Path) -> str:
    bl = blocks(path)
    lines = []
    for g in rows(bl):
        lines.append(' | '.join(f"{b['text']}({b['confidence']:.2f})" for b in g))
    return '\n'.join(lines)


if __name__ == '__main__':
    for p in sys.argv[1:]:
        print(f'===== {p} =====')
        print(dump(p))
