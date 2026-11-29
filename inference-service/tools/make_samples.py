"""Create synthetic defects on held-out OK test images.

We have no labelled defective pieces yet, so to *demonstrate* the mechanism we
paint plausible defects (scratch, rust spot, dent) on the test images, the
same idea as CutPaste / DRAEM-style synthetic anomalies. They are labelled as
synthetic everywhere (file names, report) and are never used for training.

    python tools/make_samples.py

Writes data/images/sinteticos/*.jpg + labels.json (ground-truth boxes) and
copies a small, people-free set of demo images to samples/ for the live test.
"""

from __future__ import annotations

import json
import random
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.model import load_image  # noqa: E402

KINDS = ["rayon", "oxido", "golpe"]


def piece_mask(image: Image.Image) -> np.ndarray:
    """Dark pixels = black handle; eroded so defects land inside the piece."""
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    mask = gray < 55
    mask = ndimage.binary_opening(mask, iterations=3)
    labels, n = ndimage.label(mask)
    if n == 0:
        return mask
    sizes = ndimage.sum(mask, labels, range(1, n + 1))
    mask = labels == (int(np.argmax(sizes)) + 1)  # biggest dark blob = handle
    return ndimage.binary_erosion(mask, iterations=int(0.03 * min(image.size)))


def paint(image: Image.Image, kind: str, rng: random.Random) -> tuple[Image.Image, list[int]]:
    w, h = image.size
    mask = piece_mask(image)
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        cx, cy = w // 2, h // 2
    else:
        i = rng.randrange(len(xs))
        cx, cy = int(xs[i]), int(ys[i])
    r = int(min(w, h) * rng.uniform(0.035, 0.06))
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    if kind == "rayon":  # bright scratches
        for k in range(3):
            dx, dy = rng.uniform(-1, 1) * r * 2, rng.uniform(-0.4, 0.4) * r
            d.line(
                [(cx - dx, cy - dy + k * 6), (cx + dx, cy + dy + k * 6)],
                fill=(225, 225, 220, 235),
                width=max(2, r // 10),
            )
        layer = layer.filter(ImageFilter.GaussianBlur(1))
    elif kind == "oxido":  # orange-brown rust blotch
        for _ in range(14):
            ox, oy, rr = rng.uniform(-r, r), rng.uniform(-r, r), rng.uniform(r * 0.25, r * 0.6)
            col = (rng.randint(140, 185), rng.randint(60, 95), rng.randint(20, 40), 210)
            d.ellipse([cx + ox - rr, cy + oy - rr, cx + ox + rr, cy + oy + rr], fill=col)
        layer = layer.filter(ImageFilter.GaussianBlur(2))
    else:  # golpe: dent with highlight rim
        d.ellipse([cx - r, cy - r * 0.6, cx + r, cy + r * 0.6], fill=(150, 150, 145, 200))
        d.ellipse([cx - r * 0.6, cy - r * 0.35, cx + r * 0.6, cy + r * 0.35], fill=(20, 20, 20, 230))
        layer = layer.filter(ImageFilter.GaussianBlur(1.5))

    out = Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB")
    bbox = layer.getchannel("A").getbbox() or (cx - r, cy - r, cx + r, cy + r)
    x0, y0, x1, y1 = bbox
    return out, [x0, y0, x1 - x0, y1 - y0]


def main() -> None:
    rng = random.Random(42)
    split = json.loads((ROOT / "data/split.json").read_text(encoding="utf-8"))
    src = ROOT / "data/images/piezas"
    dst = ROOT / "data/images/sinteticos"
    dst.mkdir(parents=True, exist_ok=True)
    labels = []
    for i, name in enumerate(split["test"]):
        kind = KINDS[i % len(KINDS)]
        img, bbox = paint(load_image(src / name), kind, rng)
        out = f"SINT_{kind}_{Path(name).stem}.jpg"
        img.save(dst / out, quality=92)
        labels.append({"file": out, "source": name, "kind": kind, "bbox": bbox, "synthetic": True})
    (dst / "labels.json").write_text(json.dumps(labels, indent=2), encoding="utf-8")
    print(f"{len(labels)} synthetic defects -> {dst}")

    # Small demo set for the live test (no people in any of them).
    samples = ROOT / "samples"
    samples.mkdir(exist_ok=True)
    # Chosen to show both what works and what fails (the report must include failures).
    picks = {
        "machete_ok.jpg": src / split["test"][1],
        "machete_ok_2.jpg": src / split["test"][10],
        "machete_defecto_sintetico_oxido.jpg": dst / "SINT_oxido_IMG_2296.jpg",
        "machete_defecto_sintetico_golpe.jpg": dst / "SINT_golpe_IMG_2294.jpg",
        "machete_defecto_sintetico_rayon.jpg": dst / "SINT_rayon_IMG_2299.jpg",
        "falla_defecto_no_detectado_rayon.jpg": dst / "SINT_rayon_IMG_2286.jpg",
        "falla_vista_de_canto.jpg": src / split["excluded_views"][4],
        "falla_hoja_enderezado_marmol.jpg": ROOT / "data/images/enderezado_hojas/DSC00461.jpg",
    }
    for name, path in picks.items():
        shutil.copyfile(path, samples / name)
    print(f"{len(picks)} demo images -> {samples}")


if __name__ == "__main__":
    main()
