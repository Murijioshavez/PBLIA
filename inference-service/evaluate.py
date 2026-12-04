"""Etapa 3 (DVC): evaluación.

A) Medición (despegue y torcida): regresión contra imágenes sintéticas con verdad conocida.
B) Superficie (enconchado):
   - imágenes OK reales con validación dejando una hoja fuera (tasa de falsos rechazos),
   - imágenes reales sospechosas de bandas (sin confirmación de planta),
   - bandas sintéticas de amplitud y periodo conocidos sobre hojas OK no vistas.
Escribe reports/metrics.json, reports/*.csv y figuras; registra todo en MLflow y aplica la
compuerta champion/challenger (alias 'champion' en el registro).
"""

from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402

from app.campo import measure_campo  # noqa: E402
from app.measure import guard_band, measure_profile_backlit, measure_top_backlit  # noqa: E402
from app.surface import SurfaceModel, image_features  # noqa: E402
from app.synthetic import add_bands, synth_profile, synth_top  # noqa: E402

ROOT = Path(__file__).resolve().parent
REP = ROOT / "reports"
TRACKING = os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{ROOT / 'mlflow.db'}")


def eval_measurement(med: dict, n: int = 60, seed: int = 123):
    rng = np.random.default_rng(seed)
    rows = []
    T, U = med["t_mm"], med["u_mm"]
    for i in range(n):
        d = float(rng.uniform(0.3, 8.0)) if i % 3 else float(rng.uniform(T - 0.5, T + 0.5))
        s = float(rng.uniform(0.22, 0.33))
        tilt = float(rng.uniform(-0.004, 0.004))
        noise = float(rng.uniform(1.0, 4.0))
        m = measure_profile_backlit(
            synth_profile(d, s, tilt, med["galga_mm"], noise, seed=i),
            med["galga_mm"],
            med["galga_roi_frac"],
            med["mm_por_px_perfil"],
        )
        dec = guard_band(m.value_mm, T, U)
        rows.append(
            {
                "vista": "perfil",
                "verdad_mm": round(d, 3),
                "medido_mm": round(m.value_mm, 3),
                "error_mm": round(m.value_mm - d, 3),
                "mm_por_px": round(s, 4),
                "decision": dec,
                "fuera_de_T": d > T,
                "error_grave": (dec == "aprobado" and d > T) or (dec == "rechazo" and d <= T),
            }
        )
    for i in range(n // 2):
        f = float(rng.uniform(0.2, 6.0))
        tilt = float(rng.uniform(-0.004, 0.004))
        m = measure_top_backlit(synth_top(f, med["mm_por_px_superior"], tilt, seed=1000 + i), med["mm_por_px_superior"])
        rows.append(
            {
                "vista": "superior",
                "verdad_mm": round(f, 3),
                "medido_mm": round(m.value_mm, 3),
                "error_mm": round(m.value_mm - f, 3),
                "mm_por_px": med["mm_por_px_superior"],
                "decision": guard_band(m.value_mm, med["t_torcida_mm"], U),
                "fuera_de_T": f > med["t_torcida_mm"],
                "error_grave": False,
            }
        )
    return rows


def eval_campo(manifest: dict, cp: dict):
    """Fotos de planta sin galga: índice de despegue en px. Se evalúa
    (1) repetibilidad: varias tomas de la misma hoja deben dar el mismo número;
    (2) separación plana/marcada con validación dejando una hoja fuera (umbral = punto medio
        entre la plana más alta y la marcada más baja de las otras hojas);
    (3) propuesta de clase para las hojas que el equipo aún no etiqueta."""
    items = [i for i in manifest["items"] if i["vista"] == "campo" and i["clase"] != "excluida"]
    if not items:
        return {}, []
    xmax = float(cp.get("x_max_frac", 0.88))
    rows = []
    for i in items:
        r = measure_campo(cv2.imread(str(ROOT / "data/raw" / i["path"])), x_range=(0.02, xmax))
        rows.append(
            {
                "imagen": i["path"],
                "hoja": i["hoja"].replace("campo_", ""),
                "etiqueta_visual": i["clase"],
                "despegue_px": round(r.despegue_px, 2),
                "relativo_x1000": round(1000 * r.relativo, 3),
                "pos_max": round(r.pos_frac, 2),
            }
        )
    by = {}
    for r in rows:
        by.setdefault(r["hoja"], []).append(r)
    mean = {h: float(np.mean([r["despegue_px"] for r in v])) for h, v in by.items()}
    lab = {h: v[0]["etiqueta_visual"] for h, v in by.items()}
    sds = [float(np.std([r["despegue_px"] for r in v], ddof=1)) for v in by.values() if len(v) >= 2]

    def thr_from(hs):
        pl = [mean[h] for h in hs if lab[h] == "plana"]
        mk = [mean[h] for h in hs if lab[h] == "despegue_marcado"]
        return (max(pl) + min(mk)) / 2 if pl and mk else float("nan")

    labeled = [h for h in by if lab[h] in ("plana", "despegue_marcado")]
    hits = []
    for h in labeled:
        t = thr_from([o for o in labeled if o != h])
        for r in by[h]:
            pred = "despegue_marcado" if r["despegue_px"] > t else "plana"
            hits.append(pred == lab[h])
    thr = thr_from(labeled)
    for r in rows:
        r["umbral_px"] = round(thr, 2)
        r["clase_metodo"] = "despegue_marcado" if r["despegue_px"] > thr else "plana"
    pl = [mean[h] for h in labeled if lab[h] == "plana"]
    mk = [mean[h] for h in labeled if lab[h] == "despegue_marcado"]
    metrics = {
        "campo_n_imagenes": len(rows),
        "campo_n_hojas": len(by),
        "campo_n_hojas_etiquetadas": len(labeled),
        "campo_repetibilidad_sd_px_mediana": float(np.median(sds)) if sds else float("nan"),
        "campo_repetibilidad_sd_px_max": float(max(sds)) if sds else float("nan"),
        "campo_umbral_px": thr,
        "campo_separacion_px": float(min(mk) - max(pl)) if pl and mk else float("nan"),
        "campo_acierto_loho": float(np.mean(hits)) if hits else float("nan"),
    }
    return metrics, rows


def fig_campo(rows, cm):
    hojas = sorted({r["hoja"] for r in rows})
    col = {"plana": "#2da44e", "despegue_marcado": "#cf222e", "por_confirmar": "#8c959f"}
    fig, ax = plt.subplots(figsize=(11, 3.6))
    for j, h in enumerate(hojas):
        v = [r for r in rows if r["hoja"] == h]
        ys = [r["despegue_px"] for r in v]
        ax.scatter(
            np.full(len(ys), j) + np.linspace(-0.2, 0.2, len(ys)),
            ys,
            s=16,
            color=col.get(v[0]["etiqueta_visual"], "#555"),
        )
    ax.axhline(cm["campo_umbral_px"], color="#111", ls="--", lw=1, label=f"umbral {cm['campo_umbral_px']:.1f} px")
    for k, c in col.items():
        ax.scatter([], [], color=c, label=k.replace("_", " "))
    ax.set_xticks(range(len(hojas)), hojas, fontsize=8)
    ax.set(
        ylabel="índice de despegue (px)",
        title=(
            f"Fotos de planta: {cm['campo_n_imagenes']} imágenes, {cm['campo_n_hojas']} hojas. "
            f"Repetibilidad (desv. est. mediana) {cm['campo_repetibilidad_sd_px_mediana']:.1f} px"
        ),
    )
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(REP / "fig_campo.png", dpi=150)
    plt.close(fig)


def main() -> None:
    params = yaml.safe_load((ROOT / "params.yaml").read_text())
    med, sp = params["medicion"], params["superficie"]
    REP.mkdir(exist_ok=True)
    version = (ROOT / "models" / "CURRENT").read_text().strip()
    model = SurfaceModel.load(ROOT / "models" / version / "model.json")
    thr = model.threshold

    # ---------------------------------------------------------- A) medición
    mrows = eval_measurement(med)
    with open(REP / "eval_medicion.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(mrows[0].keys()))
        w.writeheader()
        w.writerows(mrows)
    per = [r for r in mrows if r["vista"] == "perfil"]
    sup = [r for r in mrows if r["vista"] == "superior"]
    e_per = np.abs([r["error_mm"] for r in per])
    e_sup = np.abs([r["error_mm"] for r in sup])
    m_metrics = {
        "perfil_n": len(per),
        "perfil_mae_mm": float(e_per.mean()),
        "perfil_max_err_mm": float(e_per.max()),
        "perfil_frac_err_le_U": float(np.mean(e_per <= med["u_mm"])),
        # rango útil: despegues >= 1 mm (la decisión se toma en 2-3 mm; por debajo de ~1.3 px
        # la rendija no llega a aclararse del todo y el método subestima, sin efecto en el veredicto)
        "perfil_max_err_mm_rango_util": float(max(abs(r["error_mm"]) for r in per if r["verdad_mm"] >= 1.0)),
        "perfil_errores_graves": int(sum(r["error_grave"] for r in per)),
        "perfil_frac_revision_manual": float(np.mean([r["decision"] == "revision_manual" for r in per])),
        "superior_n": len(sup),
        "superior_mae_mm": float(e_sup.mean()),
        "superior_max_err_mm": float(e_sup.max()),
    }

    # ---------------------------------------------------------- B) superficie
    manifest = json.loads((ROOT / "data/processed/manifest.json").read_text())
    items = [i for i in manifest["items"] if i["vista"] == "superficie"]
    ok = [i for i in items if i["clase"] == "ok"]
    de = [i for i in items if i["clase"] == "defecto"]
    load = {i["path"]: cv2.imread(str(ROOT / "data/raw" / i["path"]), cv2.IMREAD_GRAYSCALE) for i in items}
    feats = {p: image_features(im, sp["alto_px"], sp["tile"], sp["stride"])[2] for p, im in load.items()}

    def model_without(hoja: str) -> SurfaceModel:
        tr = np.vstack([feats[i["path"]] for i in ok if i["hoja"] != hoja])
        mu, prec = SurfaceModel.fit_gaussian(tr)
        return SurfaceModel(mu, prec, thr, sp["alto_px"], sp["tile"], sp["stride"])

    srows = []
    models = {h: model_without(h) for h in {i["hoja"] for i in items}}
    for i in ok:
        s = models[i["hoja"]].image_score_from_features(feats[i["path"]])
        srows.append({"imagen": i["path"], "tipo": "real_ok", "amp": 0, "periodo": 0, "score": s, "alarma": s > thr})
    for i in de:
        s = models[i["hoja"]].image_score_from_features(feats[i["path"]])
        srows.append(
            {"imagen": i["path"], "tipo": "real_sospechosa", "amp": 0, "periodo": 0, "score": s, "alarma": s > thr}
        )
    for amp in (0.05, 0.10, 0.20, 0.30, 0.40):
        for period in (0.75, 1.5, 3.0):
            for k, i in enumerate(ok):
                im = add_bands(load[i["path"]], amp, period, seed=k)
                x = image_features(im, sp["alto_px"], sp["tile"], sp["stride"])[2]
                s = models[i["hoja"]].image_score_from_features(x)
                srows.append(
                    {
                        "imagen": i["path"],
                        "tipo": "sintetica_bandas",
                        "amp": amp,
                        "periodo": period,
                        "score": s,
                        "alarma": s > thr,
                    }
                )
    with open(REP / "eval_superficie.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(srows[0].keys()))
        w.writeheader()
        w.writerows(srows)

    def rate(tipo, **kw):
        sel = [r for r in srows if r["tipo"] == tipo and all(r[k] == v for k, v in kw.items())]
        return float(np.mean([r["alarma"] for r in sel])) if sel else float("nan")

    s_metrics = {
        "sup_threshold": thr,
        "sup_falsos_rechazos_ok_loio": rate("real_ok"),
        "sup_alarma_reales_sospechosas": rate("real_sospechosa"),
    }
    for amp in (0.05, 0.10, 0.20, 0.30, 0.40):
        s_metrics[f"sup_deteccion_bandas_amp{int(amp * 100):02d}"] = float(
            np.mean([r["alarma"] for r in srows if r["tipo"] == "sintetica_bandas" and r["amp"] == amp])
        )
    # ---------------------------------------------------------- C) campo (fotos de planta)
    c_metrics, crows = eval_campo(manifest, params.get("campo", {}))
    if crows:
        with open(REP / "eval_campo.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(crows[0].keys()))
            w.writeheader()
            w.writerows(crows)
        fig_campo(crows, c_metrics)
    metrics = {**m_metrics, **s_metrics, **c_metrics}
    (REP / "metrics.json").write_text(json.dumps({k: round(v, 4) for k, v in metrics.items()}, indent=1))

    # ---------------------------------------------------------- figuras
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
    t = np.array([r["verdad_mm"] for r in per])
    mm = np.array([r["medido_mm"] for r in per])
    ax[0].axhspan(
        med["t_mm"] - med["u_mm"],
        med["t_mm"] + med["u_mm"],
        color="#f2c94c",
        alpha=0.35,
        label="banda de guarda (revisión)",
    )
    ax[0].plot([0, 8.5], [0, 8.5], color="#888", lw=1)
    ax[0].scatter(t, mm, s=14, color="#1f6feb", label="hojas sintéticas")
    ax[0].set(
        xlabel="despegue real (mm)",
        ylabel="despegue medido (mm)",
        title=(
            f"Perfil: MAE {m_metrics['perfil_mae_mm']:.2f} mm, "
            f"máx {m_metrics['perfil_max_err_mm_rango_util']:.2f} mm (≥1 mm)"
        ),
    )
    ax[0].legend(loc="upper left", fontsize=8)
    groups = [("real_ok", "OK reales\n(LOIO)"), ("real_sospechosa", "sospechosas\nreales")]
    data = [[r["score"] for r in srows if r["tipo"] == g] for g, _ in groups]
    labels = [lbl for _, lbl in groups]
    for amp in (0.10, 0.20, 0.30, 0.40):
        data.append([r["score"] for r in srows if r["tipo"] == "sintetica_bandas" and r["amp"] == amp])
        labels.append(f"bandas\n{int(amp * 100)} %")
    for j, d in enumerate(data):
        ax[1].scatter(
            np.full(len(d), j) + np.random.default_rng(j).uniform(-0.15, 0.15, len(d)),
            d,
            s=12,
            color="#2da44e" if j == 0 else "#cf222e" if j == 1 else "#8250df",
        )
    ax[1].axhline(thr, color="#111", ls="--", lw=1, label=f"umbral = {thr:.2f}")
    ax[1].set_xticks(range(len(labels)), labels, fontsize=8)
    ax[1].set(ylabel="puntaje de anomalía", title="Superficie (enconchado)")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(REP / "fig_evaluacion.png", dpi=150)

    # ---------------------------------------------------------- MLflow + compuerta
    import mlflow
    from mlflow import MlflowClient

    run_info = json.loads((REP / "train_run.json").read_text())
    mlflow.set_tracking_uri(TRACKING)
    with mlflow.start_run(run_id=run_info["run_id"]):
        mlflow.log_metrics(metrics)
        mlflow.log_artifacts(str(REP), artifact_path="evaluation")
    gate = (
        m_metrics["perfil_max_err_mm_rango_util"] <= med["u_mm"]
        and m_metrics["perfil_errores_graves"] == 0
        and s_metrics["sup_falsos_rechazos_ok_loio"] <= 0.20
    )
    client = MlflowClient(tracking_uri=TRACKING)
    name, ver = run_info["registered_model"], run_info["model_registry_version"]
    client.set_model_version_tag(name, ver, "gate_passed", str(gate))
    if gate:
        client.set_registered_model_alias(name, "champion", ver)
    print(json.dumps({k: round(v, 3) for k, v in metrics.items()}, indent=1))
    print("compuerta:", "APROBADA -> alias champion" if gate else "NO aprobada")


if __name__ == "__main__":
    main()
