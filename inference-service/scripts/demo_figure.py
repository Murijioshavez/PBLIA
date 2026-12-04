"""Figura de demo: respuesta del servicio sobre las muestras (caja + etiqueta + medición)."""

from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CASES = [
    ("perfil_ok_1.5mm.png", None),
    ("perfil_revision_3.0mm.png", None),
    ("perfil_defecto_4.0mm.png", None),
    ("perfil_panda_7.5mm.png", None),
    ("superior_torcida_4.5mm.png", None),
    ("superficie_bandas_sinteticas.png", None),
    ("superficie_sospechosa_DSC00464.png", None),
    ("perfil_foto_campo_DSC00476.jpg", "perfil"),
]


def main() -> None:
    import os

    os.environ.setdefault("API_USER", "demo")
    os.environ.setdefault("API_PASSWORD", "demo")
    from app.main import app

    c = TestClient(app)
    auth = (os.environ["API_USER"], os.environ["API_PASSWORD"])
    fig, axes = plt.subplots(4, 2, figsize=(13, 11))
    for ax, (name, view) in zip(axes.ravel(), CASES, strict=True):
        f = ROOT / "samples" / name
        j = c.post(
            "/predict", auth=auth, files={"file": (name, f.read_bytes())}, data={"view": view} if view else {}
        ).json()
        img = cv2.cvtColor(cv2.imread(str(f)), cv2.COLOR_BGR2RGB)
        H0 = img.shape[0]
        portrait = img.shape[0] > img.shape[1]
        if portrait:  # solo para mostrar: se gira la imagen y la caja
            img = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        ax.imshow(img, aspect="equal")
        for d in j["detections"]:
            x, y, w, h = d["bbox"]
            if portrait:
                x, y, w, h = H0 - (y + h), x, h, w
            ax.add_patch(plt.Rectangle((x, y), w, h, fill=False, ec="#ff2d55", lw=2))
            ax.text(
                x,
                max(0, y - 5),
                f"{d['label']} {d['score']:.2f}",
                color="#ff2d55",
                fontsize=9,
                va="bottom",
                weight="bold",
            )
        m = j["measurements"]
        val = next(
            (f"{k} = {m[k]}" for k in ("deflexion_mm", "torcida_mm", "puntaje") if m.get(k) is not None),
            f"deflexion_px = {m.get('deflexion_px')}",
        )
        ax.set_title(f"{name}\n{j['verdict']} · {m['decision']} · {val}", fontsize=9)
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(ROOT / "reports" / "fig_demo.png", dpi=110)


if __name__ == "__main__":
    main()
