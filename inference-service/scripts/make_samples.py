"""Genera samples/ para la prueba en vivo (sin rostros: sintéticas + recortes de hoja)."""

import shutil
from pathlib import Path

import cv2

from app.synthetic import add_bands, synth_profile, synth_top

ROOT = Path(__file__).resolve().parent.parent
S = ROOT / "samples"


def main() -> None:
    S.mkdir(exist_ok=True)
    cv2.imwrite(str(S / "perfil_ok_1.5mm.png"), synth_profile(1.5, 0.27, 0.002, seed=11))
    cv2.imwrite(str(S / "perfil_revision_3.0mm.png"), synth_profile(3.0, 0.27, -0.001, seed=12))
    cv2.imwrite(str(S / "perfil_defecto_4.0mm.png"), synth_profile(4.0, 0.27, 0.001, seed=13))
    cv2.imwrite(str(S / "perfil_panda_7.5mm.png"), synth_profile(7.5, 0.27, 0.0, seed=14))
    cv2.imwrite(str(S / "superior_ok_1.0mm.png"), synth_top(1.0, seed=15))
    cv2.imwrite(str(S / "superior_torcida_4.5mm.png"), synth_top(4.5, tilt=0.002, seed=16))
    ok = cv2.imread(str(ROOT / "data/raw/superficie/ok/DSC00475_cara.png"))
    cv2.imwrite(str(S / "superficie_ok_DSC00475.png"), ok)
    g = cv2.cvtColor(ok, cv2.COLOR_BGR2GRAY)
    cv2.imwrite(str(S / "superficie_bandas_sinteticas.png"), add_bands(g, 0.4, 0.75, seed=3))
    shutil.copy(ROOT / "data/raw/superficie/defecto/DSC00464_banda.png", S / "superficie_sospechosa_DSC00464.png")
    shutil.copy(ROOT / "data/raw/perfil/DSC00476_perfil.jpg", S / "perfil_foto_campo_DSC00476.jpg")
    print(sorted(p.name for p in S.iterdir()))


if __name__ == "__main__":
    main()
