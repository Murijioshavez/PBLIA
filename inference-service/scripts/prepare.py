"""Etapa 1 (DVC): inventario de datos con hash por imagen -> data/processed/manifest.json."""

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed" / "manifest.json"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    files = sorted(p for p in RAW.rglob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg"})
    # fotos de campo: hoja física y etiqueta visual vienen de data/raw/campo/etiquetas.csv
    etq_path = RAW / "campo" / "etiquetas.csv"
    etq = {r["imagen"]: r for r in csv.DictReader(etq_path.open())} if etq_path.exists() else {}
    items = []
    for p in files:
        rel = p.relative_to(RAW).as_posix()
        vista, *rest = rel.split("/")
        if vista == "campo":
            r = etq[p.name]
            clase, hoja = r["etiqueta_visual"], "campo_" + r["hoja"]
        else:
            clase = rest[0] if vista == "superficie" else "medicion"
            # split por hoja física: todas las fotos de una misma hoja quedan juntas
            hoja = p.stem.split("_")[0] if not p.stem.startswith("WA") else "WA_punta"
        items.append({"path": rel, "vista": vista, "clase": clase, "hoja": hoja, "sha256": sha256(p)})
    if etq_path.exists():  # la etiqueta también versiona el dataset
        items.append(
            {"path": "campo/etiquetas.csv", "vista": "meta", "clase": "-", "hoja": "-", "sha256": sha256(etq_path)}
        )
    data_version = hashlib.sha256("".join(i["sha256"] for i in items).encode()).hexdigest()[:12]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"data_version": data_version, "n": len(items), "items": items}, indent=1))
    print(f"{len(items)} imágenes, data_version={data_version}")


if __name__ == "__main__":
    main()
