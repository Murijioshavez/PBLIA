# PBLIA · Inspección de enderezado de hoja (IMACASA, estación PC08)

**Equipo Sofás** · Diego Emilio García Montano · José Rafael Santos Reyes · Monica Daniela Alvarenga Mejía · Mauricio Alejandro Chávez Funes
Ingeniería de la IA · Reto IMACASA · Entrega final

> El [reporte final para IMACASA](docs/Entrega_Final_Sofas_PC08.pdf) reúne el contrato, la evidencia y el plan de desarrollo. Este README complementa el reporte con detalles técnicos y de reproducción.
>
> **Documentos de entregas anteriores:** `docs/Entrega2_Sofas_PC08.pdf`, `docs/Propuesta_ejecutiva_IMACASA_PC08.pdf`, `docs/entrega2.html` y `docs/img/entrega2/` corresponden a la Entrega 2 (PatchCore sobre machetes terminados con cacha, alcance b). Se conservan como historial; el enfoque vigente es el de este README y del reporte ejecutivo.

---

## 1. Qué resuelve el sistema

En PC08 (Enderezado) el operario endereza la hoja a ojo y mide con pie de rey el punto de mayor despegue sobre la mesa de mármol, antes y después de un minuto de deformación. La tolerancia actual es **3 mm** y la meta de la planta es **2 mm**. El sistema se limita a la **hoja** (sin cacha) y evalúa:

| Variable                        | Qué es                                                     | Cómo se obtiene                                                                                                   | Etiqueta     |
| ------------------------------- | ---------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- | ------------ |
| Deflexión máxima                | Despegue máximo entre la hoja y el mármol                  | Vista de perfil a contraluz: borde subpíxel de la hoja vs. recta de la mesa (RANSAC), escala con la galga de 3 mm | `deflexion`  |
| Altura inicial y final (h₀, h₁) | Despegue antes y después del doblez; h₁ − h₀ = deformación | La imagen da h₁; h₀ entra en el formulario (`h0_mm`)                                                              | `deflexion`  |
| Hoja panda                      | Alabeo fuera del plano, despegue grande                    | Misma medición, umbral grueso (`panda_mm = 6 mm`, provisional)                                                    | `panda`      |
| Hoja torcida                    | Desviación dentro del plano                                | Vista superior a contraluz: flecha del lomo respecto a la cuerda                                                  | `torcida`    |
| Enconchado                      | Deformación de la superficie                               | Luz rasante + modelo de anomalías entrenado solo con hojas OK                                                     | `enconchado` |

**Alcance declarado (rúbrica, sección II): (c) detección, clasificación y localización.** La clase sale de la vista y del módulo que dispara la alarma, y cada detección trae su caja en el punto de máximo despegue, de máxima flecha o en la región anómala.

**Regla de aprobación:** `h₀ ≤ T` y `(h₁ − h₀) ≤ 3 mm`, con `T = 3 mm` hoy y `T = 2 mm` como meta (variable de entorno `T_MM`). Banda de guarda con incertidumbre `U = 0.2 mm`: aprobado si `δ ≤ T − U`, revisión manual si `T − U < δ ≤ T + U`, rechazo si `δ > T + U`.

---

## 2. Estado por componente de la rúbrica

| Componente (pts)                         | Estado              | Dónde está y evidencia                                                                                                                                                                                                                                                                                        |
| ---------------------------------------- | ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Servicio de inferencia en Docker (20)    | ✅ Implementado     | `inference-service/`: FastAPI con `/health`, `/info` (Basic) y `/predict` (multipart, campo `file`), **modo c** con `label` y `measurements`. Imagen construida y probada en local y por HTTPS con el perfil `quick-tunnel` (sección 3). El perfil `tunnel` admite ngrok con dominio fijo.                    |
| Demo del modelo de visión (15)           | ✅ Implementado     | Modelo de superficie entrenado con las hojas de la visita, medición validada en 90 imágenes con verdad conocida y medición de campo probada en 47 fotos reales de planta (11 hojas). Resultados en la sección 5.3, figuras en `reports/fig_demo.png`, `reports/fig_evaluacion.png` y `reports/fig_campo.png`. |
| CI/CD (parte de MLOps, 20)               | ✅ Implementado     | `.github/workflows/inference-service.yml`: ruff, 41 pruebas (contrato, modo c, regresión de medición ≤ 0.2 mm, medición de campo, modelo), compuerta de métricas, build Docker, prueba de humo y publicación en GHCR desde `main`.                                                                            |
| Versionado de datos y modelos            | ✅ Implementado     | DVC (`data/raw.dvc`, `dvc.yaml` con 3 etapas, `dvc.lock`, `params.yaml`) + MLflow (experimento `pc08-enderezado`, modelo registrado `pc08-superficie` con alias `champion`). `model_version` y `data_version` en cada respuesta.                                                                              |
| Política de reentrenamiento              | 📄 Estudio razonado | Sección 7.3. La compuerta champion/challenger ya corre en `evaluate.py`; los disparadores automáticos esperan el flujo de datos de planta.                                                                                                                                                                    |
| Esquema de implementación en planta (10) | ✅ Documentado      | Sección 8 y reporte ejecutivo.                                                                                                                                                                                                                                                                                |
| Plan de desarrollo a 6 meses (15)        | ✅ Documentado      | Sección 9.                                                                                                                                                                                                                                                                                                    |
| Estimación de datos para producción (10) | ✅ Documentado      | Sección 10.                                                                                                                                                                                                                                                                                                   |
| Integración de las 3 estaciones (5)      | ✅ Documentado      | Sección 8.2. La demo muestra las tres estaciones. La inferencia real corresponde a PC08; PC10 y PC12 operan en modo demostración.                                                                                                                                                                             |

---

## 3. Cómo correr el servicio

### Aplicación completa en Docker

Desde la raíz del repositorio:

```bash
docker compose up -d --build --wait
```

Abre `http://127.0.0.1:8080/login` e ingresa con `inspector@imacasa.test` y la contraseña local de demostración `imacasa2026`. Puedes definir `DOCKER_DEMO_PASSWORD` antes del primer arranque para elegir otra. Si el puerto está ocupado, configura `DOCKER_APP_PORT` antes de levantar Compose.

El `Dockerfile` raíz usa PHP 8.5 con Apache, instala las dependencias de Laravel con Composer a partir de `composer.lock` y compila la interfaz con Node y `npm ci`. El servicio `app` genera la clave de Laravel, migra SQLite y prepara la demo en el primer arranque. Los datos y las fotos persisten en un volumen de Docker independiente de la instalación local. El servicio `inference` incluye el modelo PC08 y Laravel lo consulta por la red interna de Compose.

### Solo el servicio de inferencia

**Túnel temporal de PC08 para la presentación:** [comprobar `/health`](https://dpi-antibody-other-sell.trycloudflare.com/health). La URL base es `https://dpi-antibody-other-sell.trycloudflare.com`. El enlace cambia al recrear el túnel. `/info` y `/predict` requieren las credenciales de la demo.

```bash
cd inference-service
cp .env.example .env              # establecer API_USER y API_PASSWORD antes de arrancar
docker compose up -d --build --wait  # API en 127.0.0.1:8012, interfaz Laravel aparte
docker compose --profile quick-tunnel up -d --wait
docker compose logs quick-tunnel    # URL HTTPS temporal para la prueba en vivo

curl -i https://<url-del-tunel>/health                          # 200
curl -i https://<url-del-tunel>/info                            # 401
curl -i -u <usuario>:<contraseña> https://<url-del-tunel>/info  # 200 + JSON
curl -u <usuario>:<contraseña> -F "file=@samples/perfil_defecto_4.0mm.png" https://<url-del-tunel>/predict
# opcionales: -F view=perfil|superior|superficie   -F h0_mm=1.2
```

Las credenciales se configuran en `.env`, excluido por `.gitignore`. Para un dominio fijo, configura `NGROK_AUTHTOKEN` y `NGROK_DOMAIN` y usa `docker compose --profile tunnel up -d --wait`. El túnel rápido cambia de URL al volver a crearse. Para conectar la interfaz local, configura `INFERENCE_URL=http://127.0.0.1:8012`, `INFERENCE_STATION=PC08`, `INFERENCE_USER` e `INFERENCE_PASSWORD` en el `.env` de Laravel.

El contenedor incluye `superficie-1.1.0-marcas-piloto`, con dos clasificadores supervisados para manchas y marcas lineales. Sus alertas se envían a revisión manual. Los cuatro aciertos de localización corresponden a fotos de ajuste. La foto anotada reservada quedó fuera de la caja. La tarjeta del modelo conserva la procedencia del modelo base y de los pesos del piloto.

La [evidencia de Docker y HTTPS](inference-service/reports/evidencia-demo-docker.json) contiene los códigos HTTP y las respuestas JSON de las muestras, sin credenciales.

Muestras para la prueba en vivo (`samples/`, ninguna muestra personas):

| Archivo                                                | Respuesta esperada                                                                 |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------- |
| `perfil_ok_1.5mm.png`                                  | OK, `deflexion_mm ≈ 1.5`, sin detecciones                                          |
| `perfil_revision_3.0mm.png`                            | DEFECTO, `decision = revision_manual` (dentro de la banda de guarda)               |
| `perfil_defecto_4.0mm.png`                             | DEFECTO, `deflexion`                                                               |
| `perfil_panda_7.5mm.png`                               | DEFECTO, `panda`                                                                   |
| `superior_ok_1.0mm.png` / `superior_torcida_4.5mm.png` | OK / DEFECTO `torcida`                                                             |
| `superficie_ok_DSC00475.png`                           | OK (foto real; también se usó para entrenar)                                       |
| `superficie_bandas_sinteticas.png`                     | DEFECTO `enconchado`                                                               |
| `superficie_sospechosa_DSC00464.png`                   | DEFECTO `enconchado` (foto real, no confirmada por planta)                         |
| `perfil_foto_campo_DSC00476.jpg` (con `view=perfil`)   | Mide en **píxeles** y pide revisión manual: sin contraluz ni galga no certifica mm |

---

## 4. Contrato de `/predict` (modo c)

Respuesta real del contenedor a `samples/perfil_defecto_4.0mm.png`:

```json
{
    "verdict": "DEFECTO",
    "confidence": 0.96,
    "mode": "c",
    "detections": [
        { "bbox": [556, 374, 723, 35], "score": 0.96, "label": "deflexion" }
    ],
    "measurements": {
        "view": "perfil",
        "metodo": "contraluz",
        "tolerancia_mm": 3.0,
        "incertidumbre_mm": 0.2,
        "deflexion_mm": 4.012,
        "deflexion_px": 14.92,
        "mm_por_px": 0.269,
        "escala": "galga",
        "x_max_px": 937,
        "ruido_mesa_px": 0.087,
        "decision": "rechazo",
        "vista_detectada_automaticamente": true
    },
    "image_size": [1600, 500],
    "inference_ms": 186.8,
    "model_version": "superficie-1.0.0",
    "data_version": "0f535c1991e2"
}
```

- `verdict` ∈ {`OK`, `DEFECTO`}. La zona de revisión manual sale como `DEFECTO` con `confidence = 0.5` y `measurements.decision = "revision_manual"`: ante la duda, la hoja no pasa sola.
- `label` ∈ {`deflexion`, `panda`, `torcida`, `enconchado`}. `bbox = [x, y, w, h]` en píxeles de la imagen original, siempre dentro de ella.
- `confidence`: en medición crece con la distancia al límite en unidades de U (0.5 justo en T); en superficie es una logística de puntaje/umbral.
- **Vista:** si no se envía `view`, el servicio la detecta. Contraluz con franja oscura abajo = perfil; contraluz sin ella = superior; sin contraluz = superficie.
- Cada predicción se registra en `logs/predictions.jsonl` para el monitoreo (sección 7.3).

### Pipeline

1. **Vista:** campo `view` o detección automática.
2. **Perfil:** umbral a media altura entre fondo y silueta → por columna, borde superior del mármol y borde inferior de la hoja con interpolación subpíxel → recta de la mesa por RANSAC, ajustada solo donde hay rendija → despegue máximo (mediana móvil de 5 columnas) → mm con la altura de la galga medida en la misma imagen → banda de guarda → caja donde el despegue supera el 50 % del máximo.
3. **Superior:** borde superior de la silueta → cuerda entre los extremos → flecha máxima → mm con la calibración de la cámara.
4. **Superficie:** se orienta la imagen, se escala a 128 px de alto y se corta en parches de 64 px → 7 descriptores de brillo por parche → distancia de Mahalanobis al modelo de hojas OK → puntaje de la imagen (percentil 75 de los parches) contra el umbral → caja en el parche más anómalo.
5. **Fotos de planta sin contraluz ni galga (`app/campo.py`):** franja inferior de la foto (sin rostros) → borde inferior de la hoja y borde del tubo del riel trazados con programación dinámica (un camino continuo, no salta a otros bordes) → gap = riel − hoja, así la distorsión del lente se cancela porque afecta igual a los dos → recta de apoyo robusta en los puntos de menor gap → **índice de despegue en píxeles** (percentil 98). No da mm: sin galga en la toma no hay escala.

---

## 5. Modelo elegido, umbrales y resultados

### 5.0 Datos: de 13 a 62 archivos

**Por qué la primera versión usaba solo 13 imágenes.** De las fotos de la visita usamos solo recortes sin personas y con un papel claro: 5 hojas OK para entrenar el modelo de superficie, 6 sospechosas de bandas para probarlo y 2 vistas de perfil. La medición de despegue no se entrena, se valida, y la validamos con 90 imágenes sintéticas. Las 24 fotos del primer lote de Drive (DSC00499–DSC00522) las descartamos por error: las leímos como una ráfaga de la misma escena, cuando en realidad la hoja que está sobre la placa, abajo, cambia entre tomas y en algunas se ve claramente más despegada (corrección del equipo).

**Qué agregamos.** Las 48 fotos distintas de los dos lotes de Drive entran como `data/raw/campo/`:

| Elemento           | Detalle                                                                                                                                                                                                                            |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Recorte            | Solo la franja de la hoja y el riel (filas 47–76 % de la foto, media resolución, 2448 × 533 px). Los rostros quedan fuera del recorte, así que no hace falta difuminar y ninguna cara entra al repositorio                         |
| Hojas físicas      | 12 grupos (H01–H12) por hora de toma y posición: varias fotos seguidas de la misma hoja quedan en el mismo grupo. `data/raw/campo/etiquetas.csv`                                                                                   |
| Etiquetas visuales | `plana`: H01, H02, H09 · `despegue_marcado`: H07, H10 · `por_confirmar`: H03, H04, H06, H08, H11, H12 (el equipo estuvo en planta y puede confirmarlas) · `excluida`: H05 (la traza del riel cae en una soldadura; se mide a mano) |
| División           | Por hoja física, nunca por foto: en la validación se deja fuera una hoja completa con todas sus tomas, para que la misma hoja no esté de los dos lados                                                                             |
| Uso                | Medición de campo (repetibilidad y separación plana/marcada). **No** sirven para el modelo de superficie: la hoja se ve de canto y la cara mide unos 25 px de alto, menos que un parche                                            |

**Aumentos.** Los probamos en el modelo de superficie (espejo, giro ±3°, recorte 88–100 %, gamma 0.8–1.25, ruido; 6 y 12 por imagen, aplicados solo a las imágenes de entrenamiento de cada pliegue). No mejoraron: el umbral subió de 4.39 a 5.64 y a 6.07 y la alarma en fotos sospechosas bajó de 5/6 a 4/6. Tiene sentido: los descriptores ya están normalizados por brillo y no dependen de la orientación, así que los aumentos solo agregan ruido a la covarianza. Quedan implementados (`superficie.aumentos` en `params.yaml`) pero en 0. Aumentar no reemplaza hojas nuevas: 5 hojas OK con 12 variantes siguen siendo 5 hojas.

### 5.1 Qué elegimos y por qué

**Para deflexión, h₀/h₁, panda y torcida elegimos medición geométrica clásica, no un modelo entrenado.** Lo que la planta pide es un número en milímetros comparado contra 3 mm (y luego 2 mm), con incertidumbre conocida. Un borde subpíxel más una galga en la misma imagen da ese número con trazabilidad metrológica: si la galga mide 3.00 mm en la imagen, la escala está bien, y si no, la estación se bloquea. No necesita datos etiquetados para funcionar, solo para **validarse** contra el pie de rey. Con una cámara de 5 MP (≈ 0.27 mm/px), 0.2 mm son ≈ 0.75 px, alcanzable con bordes subpíxel y contraluz.

**Para enconchado elegimos detección de anomalías de una sola clase: una gaussiana multivariante (media y covarianza Ledoit-Wolf) sobre 7 descriptores de brillo por parche, con distancia de Mahalanobis.** Es el modelo más simple que cumple tres condiciones de nuestros datos: no hay hojas con enconchado confirmado (por eso una sola clase), hay solo 5 imágenes OK (por eso pocos parámetros: 7 medias y una covarianza de 7×7 estimadas con 984 parches), y no hay pesos preentrenados que dependan de imágenes de otro dominio. Los descriptores están normalizados por el brillo medio del parche, así que no cambian si cambia la ganancia de la cámara (lo verifica `tests/test_surface.py`).

Es la misma idea de PaDiM (una gaussiana por parche y distancia de Mahalanobis), pero con descriptores diseñados a mano en lugar de los de una red preentrenada. Así el camino de mejora es directo: cuando haya datos de la estación, se cambian los descriptores por los de una red y el resto del pipeline (umbral, compuerta, contrato) queda igual.

### 5.2 Umbrales elegidos

| Parámetro                | Valor                                           | Justificación                                                                                                                                               |
| ------------------------ | ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `t_mm` (deflexión)       | **3.0 mm** hoy, **2.0 mm** meta                 | Tolerancia de la planta; se cambia con `T_MM`                                                                                                               |
| `u_mm` (banda de guarda) | **0.2 mm**                                      | Incertidumbre objetivo; la medición la cumple en el 98 % de los casos y en el 100 % de los casos ≥ 1 mm (5.3)                                               |
| Zona de revisión manual  | **2.8 a 3.2 mm** (con T = 3)                    | T ± U. En la evaluación cayó ahí el 18 % de las hojas, porque el muestreo se cargó a propósito cerca de T                                                   |
| `panda_mm`               | **6.0 mm**                                      | Supuesto: el doble de la tolerancia. **Debe confirmarse con planta**                                                                                        |
| `t_torcida_mm`           | **3.0 mm**                                      | Supuesto: misma tolerancia que el despegue. **Debe confirmarse con planta**                                                                                 |
| `deformacion_max_mm`     | **3.0 mm**                                      | Regla h₁ − h₀ ≤ 3 mm de la planta                                                                                                                           |
| Umbral de superficie     | **4.39** (Mahalanobis, percentil 75 de parches) | Cuantil 0.95 de los puntajes de las 5 hojas OK en validación dejando una hoja fuera. Provisional: se recalcula con ≥ 60 hojas OK bajo la luz de la estación |

### 5.3 Resultados (`reports/metrics.json`, reproducible con `dvc repro`)

**Medición (90 imágenes sintéticas con despegue y flecha conocidos, escala 0.22–0.33 mm/px, cámara inclinada ±0.004 rad, ruido 1–4 niveles de gris):**

| Métrica                                                            | Perfil (60) | Superior (30) |
| ------------------------------------------------------------------ | ----------- | ------------- |
| Error absoluto medio                                               | 0.036 mm    | 0.031 mm      |
| Error máximo, despegues ≥ 1 mm                                     | 0.118 mm    | 0.07 mm       |
| Errores dentro de U = 0.2 mm                                       | 98.3 %      | 100 %         |
| Errores graves (aprobar una hoja fuera de T o rechazar una dentro) | **0**       | —             |

El único error mayor que U (0.21 mm) fue un despegue real de 0.35 mm: con rendijas de ~1 px la luz no alcanza a aclararse y el método subestima. No afecta la decisión, que se toma en 2–3 mm.

**Superficie (validación dejando una hoja fuera; la hoja evaluada nunca está en el entrenamiento):**

| Prueba                                                                | Resultado                                                                     |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Hojas OK reales (5)                                                   | 1 falso rechazo (DSC00464, 20 %)                                              |
| Fotos reales sospechosas de bandas (6, sin confirmar)                 | 5 de 6 dan alarma                                                             |
| Bandas sintéticas de 5–20 % de modulación                             | Solo da alarma la hoja que ya era falso rechazo; las otras 4 pasan sin alarma |
| Bandas sintéticas de 30–40 %, periodo corto (0.75 × ancho de la hoja) | 4/5 y 5/5 detectadas                                                          |
| Bandas sintéticas de periodo largo (1.5–3 × ancho)                    | No detectadas                                                                 |

Lectura honesta: **la medición geométrica funciona como se diseñó; el modelo de superficie es un prototipo funcional, no un detector validado.** Con la luz no controlada de la visita, la variación natural entre hojas OK es tan grande como bandas de hasta 20 %, y las 5 fotos "sospechosas" con alarma vienen en su mayoría de otra cámara (WhatsApp), así que parte de la alarma puede ser cambio de cámara y no defecto. Esto es un argumento a favor de la estación con luz controlada, no en contra del enfoque.

![Evaluación](inference-service/reports/fig_evaluacion.png)

**Medición de campo (47 fotos reales de planta, 11 hojas; `reports/eval_campo.csv`):**

| Métrica                                                         | Resultado                                                     |
| --------------------------------------------------------------- | ------------------------------------------------------------- |
| Repetibilidad: desviación estándar entre tomas de la misma hoja | mediana **0.8 px**, máxima 1.3 px (en hojas con 2 a 13 tomas) |
| Índice de las hojas planas (H01, H02, H09)                      | 8–18 px                                                       |
| Índice de las hojas con despegue marcado (H07, H10)             | 54–57 px                                                      |
| Separación entre la plana más alta y la marcada más baja        | 38 px, unas 45 veces la repetibilidad                         |
| Acierto plana/marcada dejando una hoja fuera                    | 5 de 5 hojas (100 %), pero con solo 5 hojas etiquetadas       |
| Umbral propuesto                                                | 36 px (punto medio entre clases)                              |

Lectura honesta: el índice es **repetible y ordena bien las hojas**, que es lo que se puede probar sin escala. Lo que no se puede probar con estas fotos es cuántos milímetros son: no hay galga ni pie de rey en la toma, y el índice depende de la distancia y del ángulo de la cámara. Por eso estas fotos validan el método de bordes en condiciones reales de planta, pero la decisión en mm sigue saliendo de la vista de perfil con galga. Las hojas H03 (40 px), H08 (35 px) y H12 (32–35 px) quedan cerca del umbral: son las primeras que conviene revisar a mano.

![Fotos de planta](inference-service/reports/fig_campo.png)

![Ejemplo de medición de campo](inference-service/reports/fig_campo_ejemplo.png)

### 5.4 Demo

Salida del servicio sobre las muestras (caja, etiqueta, puntaje y medición):

![Demo](inference-service/reports/fig_demo.png)

### 5.5 Alternativas de modelo consideradas

| Alternativa                                                   | Para qué                         | Decisión                   | Por qué                                                                                                                                                                                                                 |
| ------------------------------------------------------------- | -------------------------------- | -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Medición geométrica con contraluz y galga                     | Deflexión, h₀/h₁, panda, torcida | ✅ **Elegida**             | Da mm con incertidumbre conocida, es explicable y no necesita entrenamiento, solo calibración                                                                                                                           |
| Gaussiana de una clase sobre descriptores (Mahalanobis)       | Enconchado                       | ✅ **Elegida (prototipo)** | Funciona con 5 imágenes OK, no necesita defectos ni pesos externos, y es interpretable descriptor por descriptor                                                                                                        |
| PatchCore / PaDiM (Anomalib, red preentrenada en ImageNet)    | Enconchado                       | ⏭️ **Siguiente paso**      | Son el estado del arte en MVTec AD, pero piden de 60 a 400 imágenes OK con la luz definitiva. Con 5 fotos de luz no controlada aprenderían la luz de la nave, no el acero. Entran en el mes 3, con datos de la estación |
| Detector supervisado (YOLO, Faster R-CNN)                     | Todas                            | ❌ Descartada              | Necesita cientos de cajas etiquetadas por clase y no hay ni un defecto etiquetado. Además entrega cajas, no milímetros: no responde "¿pasa los 3 mm?"                                                                   |
| Clasificador CNN OK/DEFECTO (desde cero o con _fine-tuning_)  | Todas                            | ❌ Descartada              | Con 5 hojas OK y 6 sospechosas de superficie (y 11 hojas de planta sin escala) se sobreajusta seguro, y un sí/no no dice cuánto falta para la tolerancia ni dónde está el problema                                      |
| Regresión profunda de mm (CNN que predice el despegue)        | Deflexión                        | ❌ Descartada              | Necesita cientos de hojas con pie de rey, es una caja negra y su error no se puede trazar a una galga. Un dato metrológico debe ser auditable                                                                           |
| Autoencoder convolucional                                     | Enconchado                       | ❌ Descartada              | Necesita muchas hojas OK y tiende a reconstruir también las bandas suaves (justo el defecto), así que el error de reconstrucción no las separa                                                                          |
| Segmentación (U-Net) de la silueta                            | Perfil y superior                | ❌ No necesaria            | Con contraluz un umbral separa la silueta; la U-Net solo agregaría costo de etiquetado                                                                                                                                  |
| Modelo anterior (anomalías con machetes terminados con cacha) | —                                | ❌ Descartado              | Era otro alcance: PC08 inspecciona solo la hoja                                                                                                                                                                         |
| Sensor láser de desplazamiento o perfilómetro                 | Deflexión                        | ⏭️ Plan B de hardware      | Más exacto, pero más caro y mide un punto o una línea. Se evalúa si el estudio R&R no alcanza U ≤ 0.2 mm                                                                                                                |
| Deflectometría (patrón de franjas reflejado)                  | Enconchado                       | ⏭️ Fase 2                  | Mide la forma de la superficie, no solo el brillo, y resolvería la duda sobre el enconchado. Pide pantalla y calibración                                                                                                |

---

## 6. Limitaciones (lo que el equipo debe decir en la presentación)

1. **Los milímetros están validados en imágenes sintéticas, no en hojas reales.** Las fotos de la visita no tienen contraluz, galga ni medición de pie de rey ligada, así que no permiten validar mm. Las 48 fotos de planta (sección 5.0) sí muestran la hoja de abajo despegándose, y con ellas probamos que la medición de bordes es repetible (0.8 px) y separa hojas planas de despegadas; pero no tienen galga, así que dan un índice en píxeles, no mm. El primer entregable del plan (mes 1–3) es justamente esa validación contra pie de rey y el estudio R&R.
2. **El modelo de superficie se entrenó con 5 imágenes OK de una sola visita y con luz no controlada.** Su umbral es provisional, rechaza 1 de las 5 hojas OK (20 %) y solo detecta bandas fuertes. No hay ninguna hoja con enconchado confirmado por planta.
3. **La definición de enconchado está abierta.** En las fotos, las bandas cambian a lo largo de la hoja y no a lo ancho, lo que no cuadra con "curvatura transversal". Hay que confirmarlo con la planta.
4. **Los umbrales de panda (6 mm) y torcida (3 mm) son supuestos** hasta que la planta dé el criterio.
5. **h₀ entra por formulario.** El servicio mide h₁ en la imagen; emparejar automáticamente las dos capturas de la misma hoja queda para la estación (lector de código o la posición en la cuna).
6. **Fotos sin contraluz:** el servicio responde en píxeles y pide revisión manual. Es a propósito: no inventa milímetros.
7. **Infraestructura:** el remoto de DVC es una carpeta local del equipo (`../../../dvc-store`) y MLflow usa SQLite local. Por eso `dvc pull` solo funciona en la máquina donde se entrenó: quien clone el repo tiene el código, el modelo, las métricas (`reports/`) y las muestras (`samples/`), pero no las imágenes de `data/raw`. Para trabajo en equipo, hay que cambiar el remoto a Google Drive o S3 (`dvc remote add -d gdrive gdrive://<id>`).

---

## 7. Prácticas de MLOps

### 7.1 CI/CD (implementado)

Workflow `.github/workflows/inference-service.yml`, en cada push o PR que toque `inference-service/`:

1. `ruff check` y `ruff format --check`.
2. `pytest` (41 pruebas):
    - **Contrato** (`tests/test_api.py`): `/health` sin auth, `/info` 401/200, `/predict` 401 sin credenciales, 415 con un archivo que no es imagen, 422 sin archivo o con una vista inválida, tipos y cajas dentro de la imagen.
    - **Modo c:** `mode == "c"`, `label` válido, `measurements` con unidades, tolerancia y decisión; los 4 casos de perfil (OK, revisión, deflexión, panda), torcida, superficie, la regla h₀/h₁ y la foto de campo que no certifica mm.
    - **Regresión de la medición** (`tests/test_measure.py`): 10 siluetas sintéticas con despegue conocido entre 0.8 y 8 mm, error ≤ 0.2 mm y escala de la galga con error < 2 %; torcida, banda de guarda (T = 3 y T = 2) y detección de vista.
    - **Modelo** (`tests/test_surface.py`): tarjeta completa, coherencia de umbral y versión, invariancia a ganancia, y que las bandas fuertes suban el puntaje.
3. **Compuerta de métricas:** el job falla si `reports/metrics.json` (versionado con DVC) tiene errores graves, menos del 95 % de errores dentro de U o un error mayor que 0.2 mm en el rango útil.
4. Build de la imagen Docker y **prueba de humo** del contenedor (`/health`, 401 en `/info`, `/predict` real con una muestra).
5. En `main`, publicación en GHCR con tag = SHA y `latest`.

**Despliegue sin caída (plan para la estación):** dos contenedores detrás de un proxy local (Caddy). Se levanta la versión nueva, se espera su healthcheck y un set de imágenes de control, y se cambia el proxy. La versión anterior queda 24 h lista para rollback.

### 7.2 Versionado y reproducibilidad (implementado)

```bash
cd inference-service
pip install -r requirements-dev.txt
dvc pull                  # imágenes de data/raw desde el remoto (hoy, carpeta local del equipo; ver 6.7)
dvc repro                 # prepare -> train -> evaluate (solo corre lo que cambió)
dvc metrics show          # métricas de reports/metrics.json
mlflow ui --backend-store-uri sqlite:///mlflow.db   # experimento y registro
```

| Qué          | Cómo                                                                                                                                                                                                                                                                 |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Datos        | `data/raw` versionado con DVC (`data/raw.dvc`: 13 imágenes de la visita + 48 recortes de planta + `campo/etiquetas.csv`, 29 MB). `scripts/prepare.py` genera el manifiesto con SHA-256 por imagen y la hoja física de cada una. `data_version` = hash del manifiesto |
| Pipeline     | `dvc.yaml`: `prepare` → `train` → `evaluate`, con dependencias y parámetros (`params.yaml`) declarados. `dvc.lock` fija los hashes de la corrida entregada                                                                                                           |
| Modelos      | `models/superficie-1.0.0/` (modelo, tarjeta y manifiesto) en git. En MLflow, cada entrenamiento es un _run_ con parámetros, métricas y artefactos, y el modelo se registra como `pc08-superficie`                                                                    |
| Promoción    | `evaluate.py` aplica la compuerta (error de medición ≤ U en el rango útil, 0 errores graves, falsos rechazos ≤ 20 %) y solo entonces asigna el alias `champion` a la versión                                                                                         |
| Trazabilidad | Cada respuesta incluye `model_version` y `data_version`. El repositorio incluye los modelos ejecutables. Para reproducir el ajuste se requieren los datos originales                                                                                                 |

Evidencia: capturas del experimento, del _run_ y del registro en `inference-service/reports/mlflow/`.

El [manifiesto del piloto](inference-service/models/superficie-1.1.0-marcas-piloto/annotations.json) registra anotaciones, grupos, umbrales y SHA-256. Para repetir el ajuste con acceso a las fotos privadas, desde `inference-service`:

```bash
python -m scripts.train_surface_marks models/superficie-1.1.0-marcas-piloto/annotations.json \
  models/superficie-1.0.0 <carpeta-de-salida> --images-dir <carpeta-de-fotos>
```

### 7.3 Política de reentrenamiento (estudio razonado)

El sistema tiene dos partes que se mantienen de forma distinta:

- **Medición geométrica (deflexión, h₀/h₁, panda, torcida):** no se entrena; se **recalibra**. Calibración de escala y distorsión al inicio de cada turno; si la galga de 3 mm medida en la imagen se aparta más de 0.1 mm de su valor, la estación se bloquea hasta recalibrar.
- **Modelo de superficie (enconchado):** sí se reentrena.

| Elemento     | Política                                                                                                                                                                                                                                                                                                                                  |
| ------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Disparadores | (1) ≥ 200 hojas nuevas confirmadas por el operario desde el último entrenamiento; (2) drift: la media del puntaje de anomalía de hojas confirmadas OK se desplaza > 3 desviaciones o PSI > 0.2; (3) correcciones del operario > 5 % en una semana; (4) cambio de modelo de machete, de luz o de cámara (obligatorio); (5) mínimo mensual. |
| Datos        | Humano en el bucle: el operario confirma o corrige cada veredicto en la UI. Las hojas OK confirmadas alimentan el modelo de hojas OK; las de defecto, validación y prueba. Split por hoja y por semana; conjunto dorado congelado que nunca entra a entrenamiento.                                                                        |
| Compuerta    | Champion/challenger sobre el conjunto dorado (la versión mínima ya corre en `evaluate.py`): el nuevo solo se promueve si sensibilidad ≥ la actual y ≥ 95 %, falsos rechazos ≤ actual + 1 punto y latencia p95 < 500 ms. Luego 1 semana en sombra. Rollback: alias de producción en MLflow o proxy blue/green.                             |
| Monitoreo    | Por pieza: veredicto, confianza, mediciones, latencia, versiones. Tablero diario: tasa de defecto por turno y lote, histograma de despegues, % en zona de revisión manual, tasa de correcciones. Degradación = disparador 2 o 3 activo dos días seguidos.                                                                                 |

**Qué ya está y qué falta:** la compuerta, el registro con alias y el log de predicciones ya existen. Lo que falta es el flujo continuo de hojas confirmadas desde planta; sin él, los disparadores automáticos no tendrían datos que procesar.

---

## 8. Implementación en planta e integración

### 8.1 Estación PC08

Estación cerrada junto a la mesa de mármol: cuna con topes y galga de 3 mm, cámara de perfil a ras de mesa con luz de fondo (despegue, h₀/h₁, panda), cámara superior con luz de fondo (torcida) y luz lateral (enconchado). Computadora local que ejecuta el contenedor, monitor con OK/DEFECTO, pedal de disparo. El operario coloca la hoja, pulsa el pedal, lee el resultado y confirma o corrige.

### 8.2 Tres estaciones

El diseño contempla un contenedor por estación, con configuración, captura y modelo validados para su propio proceso. Cada estación envía veredicto e imagen al servidor central (`POST /api/v1/inspections`, token por dispositivo y cola local ante cortes de red). El catálogo admite defectos compartidos entre estaciones. La demo muestra las tres estaciones. PC08 usa el servicio de inferencia real. PC10 y PC12 muestran resultados simulados hasta que se validen sus modelos.

---

## 9. Plan de desarrollo a 6 meses

| Mes | Fase                 | Entregable                                                                         |
| --- | -------------------- | ---------------------------------------------------------------------------------- |
| 1   | Montaje y línea base | Estación en PC08, protocolo de captura, línea base del método actual (~30 hojas)   |
| 2   | Datos                | ~120–150 hojas fotografiadas con medición de pie de rey antes y después del doblez |
| 3   | Validación           | Estudio R&R (10 hojas × 3 operadores × 3 repeticiones), umbrales de 3 y 2 mm       |
| 4   | Piloto en sombra     | El sistema opina, el operario decide                                               |
| 5   | Piloto asistido      | El veredicto guía el flujo; reporte de rechazos por lote                           |
| 6   | Producción y réplica | Operación en PC08, plan de réplica en PC10 y PC12                                  |

Hardware y costos estimados: ver reporte ejecutivo (estación completa ≈ USD 16,000–19,000; piloto con fotos estandarizadas ≈ USD 1,400–3,300).

---

## 10. Datos necesarios para producción

| Defecto            | OK  | Con defecto                                                | Split        | Argumento                                            | Hojas físicas            |
| ------------------ | --- | ---------------------------------------------------------- | ------------ | ---------------------------------------------------- | ------------------------ |
| Deflexión / h₀, h₁ | —   | 30 dentro + 30 fuera de T, más R&R (90 mediciones)         | —            | Medición: se valida contra pie de rey, no se entrena | ~60                      |
| Hoja panda         | —   | Mismas 60, con criterio del operario para el umbral grueso | —            | Misma vista y algoritmo                              | (incluidas)              |
| Hoja torcida       | —   | 30 dentro + 30 fuera                                       | —            | Medición en vista superior                           | ~60 (se solapan)         |
| Enconchado         | 400 | 60 (solo validación y prueba)                              | 300/50/50 OK | Anomalías: 60–400 OK por categoría en MVTec AD       | ~65 OK + ~15 con defecto |

Total: ~120–150 hojas, con split por hoja física (todas las fotos de una hoja en el mismo conjunto).

---

## 11. Referencias

- Z. Zhang, "A flexible new technique for camera calibration," _IEEE TPAMI_, vol. 22, no. 11, pp. 1330–1334, 2000.
- P. Bergmann et al., "MVTec AD — A Comprehensive Real-World Dataset for Unsupervised Anomaly Detection," _CVPR_, 2019.
- K. Roth et al., "Towards Total Recall in Industrial Anomaly Detection," _CVPR_, 2022.
- T. Defard et al., "PaDiM: a Patch Distribution Modeling Framework for Anomaly Detection and Localization," _ICPR Workshops_, 2021.
- O. Ledoit y M. Wolf, "A well-conditioned estimator for large-dimensional covariance matrices," _J. Multivariate Analysis_, vol. 88, no. 2, 2004.
- M. A. Fischler y R. C. Bolles, "Random Sample Consensus," _Communications of the ACM_, vol. 24, no. 6, 1981.
- S. Akcay et al., "Anomalib: A Deep Learning Library for Anomaly Detection," _ICIP_, 2022.
- D. Sculley et al., "Hidden Technical Debt in Machine Learning Systems," _NeurIPS_, 2015.
