# IMACASA · Inspección visual de machetes (PBL Ingeniería de la IA)

Equipo **Sofás** · Estación **PC08 Enderezado**. La UI cubre las tres estaciones (PC08, PC10, PC12).

- `app/`, `resources/js/`: aplicación Laravel 13 + Inertia + React (login, tablero general, vista en vivo, historial).
- `inference-service/`: **servicio de inferencia** en Docker (`/health`, `/info`, `/predict`), modelo PatchCore (alcance b: veredicto + cajas) + túnel ngrok con URL fija.
- `.github/workflows/inference-service.yml`: CI del servicio (ruff, pytest del contrato, build Docker).
- `docs/`: reportes (CP1 y Entrega 2) en HTML + `build-pdf.ps1` para generar los PDF.

## Entrega 2: evidencia y plan

**Servicio en vivo (túnel fijo):** `https://mushily-brim-hydroxide.ngrok-free.dev`. Usuario HTTP Basic `imacasa`. La contraseña se envía al profesor por el canal del curso; no está en el repositorio.

```bash
curl -i https://mushily-brim-hydroxide.ngrok-free.dev/health                  # 200
curl -i https://mushily-brim-hydroxide.ngrok-free.dev/info                    # 401
curl -i -u imacasa:<password> https://mushily-brim-hydroxide.ngrok-free.dev/info  # 200 + JSON
curl -i -u imacasa:<password> -F "file=@inference-service/samples/machete_defecto_sintetico_golpe.jpg" https://mushily-brim-hydroxide.ngrok-free.dev/predict
```

- [Plan técnico (PDF, 14 páginas)](docs/Entrega2_Sofas_PC08.pdf). Incluye la arquitectura PC08/PC10/PC12, el bosquejo de la cabina, el plan a seis meses, la cotización y la estimación de datos por defecto. Fuente: [docs/entrega2.html](docs/entrega2.html).
- [Propuesta ejecutiva para IMACASA (PDF, 2 páginas)](docs/Propuesta_ejecutiva_IMACASA_PC08.pdf). Resume el caso de negocio, el piloto, la inversión y los riesgos de adopción. Fuente: [docs/imacasa-ejecutivo.html](docs/imacasa-ejecutivo.html).
- [Ejemplos y respuestas de inferencia](docs/img/entrega2). Hay casos OK y con defecto localizado, además de fallas explicadas en la sección 4 del plan técnico.

### Dónde está cada punto de la rúbrica

| Componente                                     | En el repositorio                                                                                                                                                 | En el plan técnico (PDF)                                          |
| ---------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| Servicio de inferencia en Docker (API)         | [`inference-service/`](inference-service) (`Dockerfile`, `docker-compose.yml`, `app/`), [pruebas del contrato](inference-service/tests)                           | Sección 3                                                         |
| Demo del modelo de visión                      | [`train.py`](inference-service/train.py), [tarjeta del modelo](inference-service/models/current/model_card.json), [imágenes de prueba](inference-service/samples) | Sección 1 (alcance b) y sección 4 (pipeline, ejemplos y fallas)   |
| Prácticas de MLOps                             | [Workflow del servicio](.github/workflows/inference-service.yml) y [workflow de la app](.github/workflows/tests.yml); tabla [Estado de MLOps](#estado-de-mlops)   | Sección 6                                                         |
| Plan de desarrollo a 6 meses                   | —                                                                                                                                                                 | Sección 8 (fases, hardware, infraestructura, requisitos, riesgos) |
| Esquema de implementación en planta            | [Bosquejo de la cabina](docs/img/entrega2/cabina-pc08.svg)                                                                                                        | Sección 5                                                         |
| Estimación de datos para producción            | —                                                                                                                                                                 | Sección 7                                                         |
| Arquitectura e integración de las 3 estaciones | App web con las tres estaciones (`app/`, `resources/js/`)                                                                                                         | Sección 2 y sección 9                                             |

### Estado de MLOps

| Tema                  | Disponible en el repositorio                                                                                                                                                                                                                                                   | Plan para piloto y producción                                                                                                                                                                                                                                         |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| CI y despliegue       | [GitHub Actions](.github/workflows/inference-service.yml) ejecuta Ruff, las pruebas del contrato, valida la tarjeta del modelo y construye Docker cuando cambia el servicio. La rama principal publica una imagen con el SHA del commit.                                       | Levantar la versión candidata en paralelo, verificar salud y muestras de control y cambiar el proxy cuando pase. Mantener la versión anterior lista para revertir el tráfico.                                                                                         |
| Versionado            | [Tarjeta del modelo](inference-service/models/current/model_card.json), [manifiesto](inference-service/models/current/data_manifest.json) y [partición del demo](inference-service/data/split.json). La API devuelve las versiones del modelo y datos, y Laravel las registra. | Versionar con DVC las imágenes de planta y registrar candidatos y modelos aprobados con MLflow.                                                                                                                                                                       |
| Reentrenamiento       | Entrenamiento y promoción manual. El demo conserva el modelo actual porque la entrega cerró sin un nuevo conjunto de hojas de PC08.                                                                                                                                            | Evaluar tras 200 imágenes nuevas confirmadas, cambios de cámara o proceso, deriva sostenida o en la revisión mensual. QA confirma las piezas y etiqueta los defectos. Separar por pieza física y semana y conservar un conjunto dorado congelado.                     |
| Promoción y reversión | La tarjeta registra el umbral y las métricas del demo.                                                                                                                                                                                                                         | Exigir sensibilidad `≥ 95 %` y al menos la del modelo actual, falsos positivos `≤` los del actual + 1 punto porcentual y latencia `p95 < 500 ms`. Ejecutar una semana en sombra antes de promover. Volver a la versión anterior mediante el proxy si hay degradación. |
| Monitoreo             | El servicio registra veredicto, confianza, puntaje, cajas, latencia y versiones por predicción.                                                                                                                                                                                | Configurar alertas por deriva, falsas alarmas, correcciones de QA y latencia. Enviar a QA las piezas cuyo puntaje esté cerca del umbral y medir cuántas necesitan esa revisión.                                                                                       |

El piloto propuesto requiere validar el tiempo de ciclo, las tolerancias, los criterios de aceptación, la captura con luz fija y la infraestructura de planta. La sección 6 del plan técnico detalla disparadores y controles.

## Levantar la app

Requisitos: PHP 8.3+, Composer y Node 22+.

```bash
composer install
npm install
cp .env.example .env
php artisan key:generate
touch database/database.sqlite
php artisan migrate --seed       # estaciones, catálogo de defectos, usuario demo y 2 semanas de historial simulado
composer run dev                 # servidor + vite
```

- Usuario demo: `inspector@imacasa.test`
- Contraseña: `imacasa2026` (se cambia con `DEMO_USER_PASSWORD`)

Para alimentar la vista en vivo durante la demo:

```bash
php artisan inspections:simulate --station=PC08 --interval=3
```

## ¿Dónde se guardan las imágenes?

**Nunca en la base de datos ni en git.**

- **Disco de Laravel Filesystem.** Las imágenes van a un disco configurado con `INSPECTIONS_DISK`; la tabla `inspections` solo guarda `image_disk` e `image_path`.
    - `local` (por defecto): `storage/app/private/inspections/...`. Es privado y no requiere `storage:link`.
    - `s3`: Cloudflare R2, AWS S3 o MinIO. Hay que llenar las variables `AWS_*` (hay un ejemplo de R2 en `.env.example`) y ejecutar `composer require league/flysystem-aws-s3-v3`.
- **Ruta:** `inspections/{estación}/{aaaa}/{mm}/{dd}/{uuid}.{ext}`.
- **Acceso:** se sirven solo a usuarios autenticados por `GET /{equipo}/inspections/{id}/image`. En S3 o R2 esa ruta redirige a una URL firmada de 5 minutos.
- **Retención:** `php artisan inspections:prune-images` corre diario. Borra las imágenes OK después de 30 días y las de defecto después de 365, y conserva la fila.
- **Código:** `app/Services/Inspections/InspectionImageStore.php`.

## API para la PC de borde (cámara)

```bash
curl -X POST https://<host>/api/v1/inspections \
  -H "Authorization: Bearer $INSPECTION_INGEST_TOKEN" -H "Accept: application/json" \
  -F station=PC08 -F image=@pieza.jpg -F verdict=defect -F defect=golpes \
  -F confidence=0.91 -F model_name=patchcore-wrn50 -F latency_ms=32 \
  -F 'meta={"bbox":[0.41,0.45,0.06,0.12]}'
```

La API rechaza (422) defectos de otra estación y defectos que se miden con instrumento (por ejemplo `enconchado`).

## Servicio de inferencia + túnel (Entrega 2)

```bash
cd inference-service
cp .env.example .env              # definir API_PASSWORD, NGROK_AUTHTOKEN y NGROK_DOMAIN
docker compose up -d --build      # URL fija: https://<NGROK_DOMAIN>
```

La imagen ya trae el backbone (ONNX) y el modelo promovido (`models/current`): no descarga nada al arrancar. Sin cuenta de ngrok (URL aleatoria que cambia al reiniciar): `docker compose --profile quick up -d api quick-tunnel` y luego `docker compose logs quick-tunnel`.

Las pruebas (imágenes de ejemplo en `inference-service/samples/`; en PowerShell usar `curl.exe`):

```bash
curl -i https://<url>/health
curl -i https://<url>/info
curl -i -u imacasa:<password> https://<url>/info
curl -i -u imacasa:<password> -F "file=@inference-service/samples/machete_ok.jpg" https://<url>/predict
```

Para que la UI use el servicio real, en el `.env` de Laravel: `INFERENCE_URL=http://localhost:8000`, `INFERENCE_PASSWORD=<password>`.

### Reentrenar el modelo

Las fotos no están en git (se versionan con DVC en producción). Con las imágenes en `inference-service/data/images/piezas/`:

```bash
cd inference-service
pip install -r requirements-dev.txt
python tools/make_samples.py          # defectos sintéticos de prueba + imágenes de samples/
python train.py --promote             # banco de memoria + umbral (10 % falsas alarmas en validación)
python train.py --recalibrate models/<version> --target-fpr 0.05 --promote   # solo cambia el umbral
```

`tools/export_backbone.py` (requiere PyTorch) regenera `models/backbone/resnet18_l2l3.onnx`; no hace falta para servir ni para probar.

## Tests

```bash
php artisan test                                       # Laravel (incluye tests/Feature/Inspections)
cd inference-service && pip install -r requirements-dev.txt && ruff check . && pytest
```
