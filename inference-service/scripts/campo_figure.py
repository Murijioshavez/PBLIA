"""Figura del reporte: dos fotos de planta (solo la franja de la hoja, sin rostros) con los
bordes trazados. python -m scripts.campo_figure"""

from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from app.campo import measure_campo  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CASES = [("DSC00599_campo.jpg", "hoja H09 (plana)"), ("DSC00610_campo.jpg", "hoja H10 (despegue marcado)")]


def main() -> None:
    fig, axs = plt.subplots(2, 1, figsize=(10, 2.6))
    for ax, (name, title) in zip(axs, CASES, strict=True):
        img = cv2.imread(str(ROOT / "data/raw/campo" / name))
        r = measure_campo(img)
        y0, y1 = int(min(r.y_hoja.min(), r.y_riel.min()) - 60), int(r.y_riel.max() + 40)
        ax.imshow(cv2.cvtColor(img[y0:y1], cv2.COLOR_BGR2RGB))
        ax.plot(r.xs, r.y_hoja - y0, color="#ff3b30", lw=1.2, label="borde de la hoja")
        ax.plot(r.xs, r.y_riel - y0, color="#0a84ff", lw=1.2, label="riel (referencia recta)")
        ax.set_title(f"{name.split('_')[0]}: {title}, índice {r.despegue_px:.1f} px", fontsize=9)
        ax.axis("off")
    axs[0].legend(fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(ROOT / "reports" / "fig_campo_ejemplo.png", dpi=170, bbox_inches="tight")


if __name__ == "__main__":
    main()
