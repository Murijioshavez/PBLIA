"""Call the *running* service on the demo images and save the evidence.

    python tools/run_examples.py --url https://<tunnel> --user imacasa --password ***

For every image in samples/ it POSTs to /predict, stores the JSON response and
an image with the returned boxes drawn, in ../docs/img/entrega2/. These are the
"ejemplos reales corriendo el servicio" of the report (section IV).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx
from PIL import ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.model import load_image  # noqa: E402


def draw(image_path: Path, response: dict, out: Path) -> None:
    img = load_image(image_path)
    d = ImageDraw.Draw(img)
    w = max(3, img.width // 250)
    try:
        font = ImageFont.truetype("arial.ttf", max(16, img.width // 40))
    except OSError:
        font = ImageFont.load_default()
    for det in response.get("detections", []):
        x, y, bw, bh = det["bbox"]
        d.rectangle([x, y, x + bw, y + bh], outline=(230, 30, 30), width=w)
        d.text((x, max(0, y - font.size - 4)), f"{det['score']:.2f}", fill=(230, 30, 30), font=font)
    color = (20, 150, 60) if response["verdict"] == "OK" else (210, 30, 30)
    banner = f"{response['verdict']}  conf {response['confidence']:.2f}  ({response['inference_ms']:.0f} ms)"
    d.rectangle([0, 0, img.width, font.size + 16], fill=color)
    d.text((10, 6), banner, fill=(255, 255, 255), font=font)
    img.thumbnail((900, 900))
    img.save(out, quality=88)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--user", default="imacasa")
    ap.add_argument("--password", required=True)
    ap.add_argument("--samples", default=str(ROOT / "samples"))
    ap.add_argument("--out", default=str(ROOT.parent / "docs" / "img" / "entrega2"))
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    with httpx.Client(timeout=60, auth=(args.user, args.password)) as client:
        for path in sorted(Path(args.samples).glob("*.jpg")):
            with path.open("rb") as fh:
                r = client.post(f"{args.url.rstrip('/')}/predict", files={"file": (path.name, fh, "image/jpeg")})
            r.raise_for_status()
            body = r.json()
            results[path.name] = body
            draw(path, body, out_dir / f"resultado_{path.stem}.jpg")
            print(f"{path.name:45s} {body['verdict']:8s} conf={body['confidence']:.2f} boxes={len(body['detections'])}")
    (out_dir / "respuestas.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
