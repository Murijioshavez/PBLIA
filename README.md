# IMACASA · Inspección visual de machetes (PBL Ingeniería de la IA)

Equipo **Sofás** · Estación **PC08 Enderezado**. La UI cubre las tres estaciones (PC08, PC10, PC12).

- `app/`, `resources/js/`: aplicación Laravel 13 + Inertia + React (login, tablero general, vista en vivo, historial).
- `inference-service/`: **servicio de inferencia** en Docker (`/health`, `/info`, `/predict`), modelo PatchCore (alcance b: veredicto + cajas) + túnel ngrok con URL fija.
- `.github/workflows/inference-service.yml`: CI del servicio (ruff, pytest del contrato, build Docker).
- `docs/`: reportes (CP1 y Entrega 2) en HTML + `build-pdf.ps1` para generar los PDF.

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
