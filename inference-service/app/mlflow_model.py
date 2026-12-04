"""Envoltorio pyfunc para registrar el modelo de superficie en MLflow (models-from-code)."""

import mlflow
import pandas as pd


class SurfacePyfunc(mlflow.pyfunc.PythonModel):
    def load_context(self, context):
        from app.surface import SurfaceModel

        self.model = SurfaceModel.load(context.artifacts["model_json"])

    def predict(self, context, model_input: pd.DataFrame, params=None):
        """Entrada: columna 'path' con rutas de imagen. Salida: puntaje y veredicto."""
        import cv2

        rows = []
        for p in model_input["path"]:
            score, bbox, _ = self.model.score(cv2.imread(p, cv2.IMREAD_GRAYSCALE))
            rows.append({"score": score, "anomalo": bool(score > self.model.threshold), "bbox": bbox})
        return pd.DataFrame(rows)


mlflow.models.set_model(SurfacePyfunc())
