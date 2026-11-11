# Checkpoint 1 — Inspección visual de defectos asistida por IA (IMACASA)

**Equipo:** Sofás · **Estación:** PC08 — Enderezado · **Subgrupo 1**
**Integrantes:** _(completar)_
**URL del túnel:** `https://<subdominio>.trycloudflare.com` _(se imprime en `docker compose logs tunnel`)_
**Credenciales de prueba para `/info`:** usuario `imacasa` · contraseña _(la de `MOCK_PASSWORD`)_
**Repositorio:** https://github.com/Murijioshavez/PBLIA

> Borrador en texto. La versión maquetada es `docs/reporte.html`; el PDF se genera con `docs/build-pdf.ps1`.

---

## 1. Análisis de defectos de PC08 y cantidad de imágenes (req. 4)

### 1.1 Criterio de viabilidad

En Enderezado la pieza es la **hoja sin cacha**, después del tratamiento térmico. Los defectos son de dos tipos: **superficiales** (textura, color, marcas) y **geométricos** (la forma de la hoja en 3D). Para cada punto nos hicimos tres preguntas:

1. **¿El defecto produce un cambio visible en intensidad o color en una vista superior?** Si la respuesta es sí, alcanza con **CV 2D** bajo luz difusa controlada.
2. **¿El defecto es un relieve pequeño (un hundimiento o un poro) que con luz difusa casi no da contraste?** Entonces hace falta **iluminación rasante** y más resolución.
3. **¿El defecto es una desviación de forma con tolerancia en mm?** Si se ve en una silueta (vista de perfil o de canto a contraluz), es CV con **captura especial y calibración px→mm**. Si la desviación es transversal y queda oculta en toda silueta practicable, se queda con **instrumento**.

### 1.2 Tabla de viabilidad

| Defecto | Viabilidad | Por qué | Tarea de ML | Imágenes con defecto / sin defecto |
|---|---|---|---|---|
| **Golpes** | CV con captura especial (luz rasante) | Es un hundimiento de 0.5–3 mm. Con luz difusa sobre acero pulido casi no se ve; con luz rasante proyecta sombra o brillo. | Detección de objetos | **350 / pool OK** |
| **Huellas** | CV 2D | Son marcas de manipulación o de herramienta que cambian el reflejo; se ven en la vista superior difusa. | Detección de anomalías (mapa de calor) | **60 / pool OK** (solo val/test) |
| **Poros** | CV con captura especial (rasante + ≤0.1 mm/px) | Un poro de 0.3–1 mm ocupa 2–6 px a 0.16 mm/px, que es el límite. Se procesa en *tiles* a mayor resolución. | Detección de objetos pequeños (*tiling*) | **400 tiles / pool OK** |
| **Ondulado del lomo** | CV con captura especial (perfil a contraluz + px→mm) | Es una ondulación del lomo fuera del plano. Desde arriba es invisible; en la silueta de perfil se mide como la desviación del borde respecto a una recta. | Medición geométrica (visión clásica) | **30 / 30 + estudio R&R** |
| **Enconchado** | **Se queda con instrumento** | Es una curvatura **transversal** (a lo ancho de la hoja). En la vista superior no hay contraste. La única silueta que la muestra es de punta a punta, a lo largo de ~60 cm de hoja, y ahí la propia hoja se ocluye. Requiere una galga sobre un mármol, o en el futuro un perfilómetro láser. | — | **0** (alternativa: galga) |
| **Torcido** | CV con captura especial (canto + vista superior a contraluz + px→mm) | La flecha en el plano se ve en la silueta superior y la flecha fuera del plano en la vista de canto. Se compara contra la tolerancia en mm. | Medición geométrica (visión clásica) | **30 / 30 + estudio R&R** |
| **Mal pulido** | CV 2D | Se ve como una textura o un brillo no uniforme bajo luz difusa. | Detección de anomalías + clasificación | **80 / pool OK** |
| **Hoja ampollada/quemada** | CV 2D (color calibrado) | La quemadura cambia el color (azulado o pajizo) y la ampolla rompe la textura. Necesita balance de blancos fijo. | Segmentación (mapa de anomalía) | **80 / pool OK** |

**Pool OK compartido:** 400 imágenes sin defecto (300 train / 50 val / 50 test). Las usan todos los modelos de superficie.

### 1.3 Argumento de las cifras

- **Anomalía (PatchCore).** El modelo se entrena **solo con piezas OK**. En MVTec AD cada categoría tiene entre 60 y 400 imágenes buenas de entrenamiento [2], así que 300 OK son suficientes para el banco de memoria. Las imágenes con defecto (60–80 por tipo) se usan solo para **validar y fijar el umbral**: unas 30 por tipo en val y 30 en test dan un intervalo de confianza útil para la sensibilidad.
- **Detección supervisada (golpes, poros).** Partimos de pesos preentrenados en COCO (*transfer learning*). Ultralytics sugiere ≥1 500 imágenes por clase para el máximo desempeño [4]; como no tenemos fotos, fijamos un **mínimo viable de 350–400**, dividido 70/15/15. Esa base se amplía en planta con *active learning*. Los poros ocupan pocos píxeles, así que se cuentan en *tiles* de 640×640 recortados de la imagen de 12 MP.
- **Aumentación (no cuenta como imagen nueva).** Usamos volteos horizontal y vertical, rotación de ±5°, brillo y contraste de ±15 % y ruido. **No** variamos el tono (*hue*), porque el color es justamente la señal de "quemada".
- **Desbalance.** Los defectos son raros (<5 % de la producción, a validar con IMACASA). Por eso las piezas defectuosas se recolectan del **contenedor de rechazo**, no al azar. Además, el entrenamiento usa muestreo balanceado o *focal loss*.
- **División por machete, no por imagen.** Todas las fotos de un mismo machete van al mismo split. Así se evita la fuga de información entre train y test.
- **Medición.** No se entrena nada. Se validan el algoritmo y la calibración con un **estudio R&R** (10 piezas × 3 operadores × 3 repeticiones = 90 mediciones) contra la galga, más 30 piezas fuera y 30 dentro de tolerancia para fijar el umbral.

### 1.4 Protocolo de captura

| Vista | Iluminación | Para qué |
|---|---|---|
| Superior, cara A y cara B | Luz difusa (domo o panel difusor), polarizador | Huellas, mal pulido, quemada |
| Superior, cara A y cara B | Rasante desde 4 direcciones, disparadas una tras otra (4 tomas fusionadas) | Golpes, poros |
| Superior a contraluz | Retroiluminación LED | Torcido en el plano |
| De canto (lomo hacia la cámara) | Retroiluminación LED | Ondulado del lomo, torcido fuera del plano |

- **Fondo:** negro mate para las vistas superiores y retroiluminado para las siluetas.
- **Referencia de escala:** un patrón de tablero de ajedrez para calibrar al inicio de cada turno [7], más una regla grabada en el *fixture*, visible en cada toma.
- **Posicionamiento:** un *fixture* con topes (en V) para que la hoja quede siempre en la misma posición. Cada pieza se recoloca 3 veces para ganar variabilidad.
- **Imágenes por machete:** 2 caras × (1 difusa + 1 rasante fusionada) = **4 imágenes de superficie**, más **2 siluetas**. Con 3 recolocaciones salen 12 imágenes de superficie por machete.

**Machetes físicos necesarios (estimado):**

| Grupo | Cálculo | Machetes |
|---|---|---|
| Pool OK | 400 imágenes ÷ 4 imágenes por pose, con 2 poses | **~50 OK** |
| Golpes | 350 imágenes; un golpe se ve en ~2 imágenes por pose × 3 poses = 6 | **~60** |
| Poros | 400 tiles; ~20 tiles útiles por machete | **~20** |
| Mal pulido / quemada / huellas | ~6 imágenes útiles por machete | **~15 de cada uno** |
| Geometría | 30 fuera + 30 dentro de tolerancia (más 10 del estudio R&R, reutilizados) | **~60** |
| **Total** | Hay solapamiento: una pieza puede tener varios defectos | **≈ 180–230** |

---

## 2. Modelos preentrenados (req. 3)

| Candidato | Tarea | Por qué encaja | Tamaño | Latencia esperada | Ref. |
|---|---|---|---|---|---|
| **PatchCore** | Detección y localización de anomalías | Se entrena solo con piezas OK, que es lo único que habrá al inicio. Su mapa de calor da la zona del defecto. Es estado del arte en MVTec AD (AUROC de imagen ≈99 %). | Backbone WideResNet-50 (~69 M parámetros; se usan capas intermedias) más un banco de memoria reducido por *coreset* | Decenas a cientos de ms por imagen en GPU, según el tamaño del *coreset* | [1], [3] |
| **EfficientAD** | Detección de anomalías | Hace la misma tarea que PatchCore pero está diseñado para latencia de milisegundos, útil si el ciclo se acorta o si se usa una Jetson. | Red PDN pequeña tipo *student–teacher* más un autoencoder | ~ms en GPU según el artículo | [5] |
| **YOLOv8 / YOLO11 (det/seg)** | Detección y segmentación supervisada | Da el **tipo** de defecto y su caja. Encaja con golpes y poros, y con quemada si se usa la variante -seg. Se ajusta desde COCO. Los detectores de esta familia son la referencia en NEU-DET y GC10-DET (defectos de acero) [8], [9]. | n: 3.2 M · s: 11.2 M parámetros | ~1–5 ms en GPU (s, 640 px) | [4] |
| **Visión clásica (OpenCV)** | Medición | Para torcido y ondulado basta con calibración, bordes con precisión subpíxel y ajuste de una recta. No requiere datos de entrenamiento y es explicable en mm. | — | <50 ms en CPU | [7] |

**Modelo principal: PatchCore (con la librería Anomalib [3]).**

- **Encaja con los datos que habrá.** El día 1 solo habrá piezas OK, y PatchCore no necesita etiquetas de defecto.
- **Cubre varios defectos a la vez.** Un solo modelo cubre huellas, mal pulido, quemada y parte de golpes y poros. Su mapa de calor alimenta el recuadro rojo que muestra la UI.
- **La latencia no es crítica.** El ciclo de Enderezado es de varios segundos por machete, así que el costo de PatchCore no importa.

**Fase 2 (con más de 300 etiquetas por clase):** se agrega **YOLOv8s-seg**, que nombra el tipo de defecto con más precisión. Mientras tanto, el tipo lo asigna un clasificador ligero sobre el recorte anómalo. Torcido y ondulado se resuelven con el **módulo de medición clásica**. **Enconchado no pasa por ningún modelo.**

**Qué modelo cubre cada defecto:**

| Modelo | Defectos que cubre |
|---|---|
| PatchCore | Huellas, mal pulido, quemada, golpes y poros (con luz rasante) |
| YOLO | Golpes, poros, quemada (seg) |
| Visión clásica | Torcido, ondulado del lomo |

---

## 3. Arquitectura y servicios (req. 2)

```mermaid
flowchart LR
  S[Sensor de presencia / pedal] --> C[Cámara industrial GigE/USB3<br/>obturador global]
  L[Iluminación: difusa, rasante x4, contraluz] -.estroboscopio.-> C
  C --> E[PC de borde en la estación<br/>Jetson Orin / IPC con GPU<br/>pypylon + PatchCore + medición]
  E -- "HTTPS POST /api/v1/inspections<br/>imagen + veredicto (Bearer token)<br/>cola local si no hay red" --> A[Laravel 13 API]
  A --> DB[(PostgreSQL<br/>inspecciones, estaciones, defectos)]
  A --> OS[(Almacenamiento de objetos<br/>Cloudflare R2 / MinIO)]
  U[UI web Inertia + React<br/>tablet en estación / PC supervisor] -- "sondeo cada 2 s" --> A
  A -- "URL firmada 5 min" --> U
  T[Cloudflare Tunnel] --- A
```

| Pieza | Servicio | Por qué |
|---|---|---|
| Captura | SDK Basler pylon / `pypylon` en la PC de borde, con disparo por sensor | Hay que sincronizar el estroboscopio con las 4 luces rasantes. El SDK lo controla directamente. |
| Inferencia | **Edge** (Jetson Orin o PC industrial con GPU) | No depende del internet de la planta. Evita subir 4–6 imágenes de 12 MP por pieza y da baja latencia. La nube solo se usa para reentrenar. |
| Envío | HTTPS multipart con token *Bearer* (`INSPECTION_INGEST_TOKEN`) y cola local *store-and-forward* | Si la red se cae no se pierden inspecciones. Ya está implementado en `POST /api/v1/inspections`. |
| Base de datos | **PostgreSQL** en producción, SQLite en la demo | Los datos son relacionales (inspección ↔ estación ↔ defecto, con N:M para defectos compartidos). Hay índices por fecha y estación para el historial. |
| Imágenes | **Almacenamiento de objetos compatible con S3** (Cloudflare R2, o MinIO *on-premise*) | Ver 3.1. |
| Túnel | **Cloudflare Tunnel** | Da HTTPS automático. La conexión es saliente, así que no hay que abrir puertos en la planta. El *quick tunnel* es gratis y no requiere cuenta. |
| UI | Laravel + Inertia + React (web) | Ver sección 4. |

### 3.1 Cómo se guardan las imágenes

- **Nunca en la base de datos ni en git.** La tabla `inspections` solo guarda `image_disk` e `image_path`. Las imágenes viven en un **disco de Laravel Filesystem**.
- **Un solo punto de configuración.** `INSPECTIONS_DISK=local` en desarrollo (`storage/app/private`, privado) o `s3` en producción (R2, S3 o MinIO). Cambiar de uno a otro no requiere tocar código.
- **Rutas particionadas.** El formato es `inspections/{estación}/{aaaa}/{mm}/{dd}/{uuid}.{ext}`. Así las reglas de ciclo de vida del bucket y la retención actúan sobre prefijos completos, y el nombre (UUID) es único y no se puede adivinar.
- **Privadas.** Las imágenes se sirven solo a usuarios autenticados por `GET /{equipo}/inspections/{id}/image`. En S3 o R2 esa ruta **redirige a una URL firmada de 5 minutos**, de modo que los bytes no pasan por PHP. En disco local la imagen se transmite con `nosniff` y CSP `sandbox`.
- **Retención.** El comando `inspections:prune-images` corre diario a las 03:00. Borra las imágenes OK después de 30 días y las de defecto después de 365, y conserva la fila para el historial. Las imágenes con defecto son el futuro dataset, por eso se guardan más tiempo.
- **Volumen estimado.** Un JPEG de 12 MP pesa ~4 MB. Con 6 imágenes por pieza son ~24 MB por pieza. Con 1 000 piezas al día son ~24 GB diarios. Por eso se usa almacenamiento de objetos con retención, y en la nube solo se guarda una **vista comprimida** más las imágenes de defecto a resolución completa.

### 3.2 Concepto de captura en planta

- **Cámara de superficie: 2 cámaras de área a color de 12 MP con obturador global.** Usan el sensor Sony IMX304 (4096×3000), por ejemplo la Basler ace acA4112-20uc. Cada una cubre media hoja (~330 mm de campo de visión), lo que da **≈0.08 mm/px**, suficiente para poros de 0.3 mm (unos 4 px).
  - Se descartó una sola cámara de 12 MP: daría 0.16 mm/px, el límite para poros.
  - Se descartó una cámara **lineal** porque obligaría a añadir un transportador con *encoder*. Es buena opción si IMACASA ya mueve las hojas en banda.
- **Cámara de silueta: 1 cámara monocromática de 5 MP con obturador global.** Usa el sensor Sony IMX264, por ejemplo la Basler ace acA2440-20gm, con retroiluminación para el perfil y el canto.
- **Obturador global:** evita la distorsión por movimiento si la pieza no está totalmente quieta.
- **Iluminación:** un domo o panel difuso para lo superficial, 4 barras LED a 10–15° para la luz rasante (disparadas una tras otra) y un panel de contraluz. Todo se dispara desde la cámara (I/O) para que la luz ambiente no influya.
- **Soporte (boceto):**
  - Marco de perfil de aluminio de 40×40 con capucha negra que bloquea la luz ambiente.
  - Mesa con *fixture* en V y topes, y la regla grabada.
  - Dos cámaras cenitales a ~600 mm sobre la mesa, más la cámara lateral a la altura del lomo.
  - Barras rasantes en los 4 bordes de la mesa y el panel de contraluz bajo una mesa de acrílico opal.

```
            [cam A]      [cam B]          ← 2 × 12 MP a ~600 mm
               \            /
   ┌────────── capucha negra ──────────┐
   │ ▬ barra rasante                    │
   │ ▌  ═══════ machete ═══════▶  ▐     │ ← fixture en V + regla grabada
   │ ▬ barra rasante   (panel contraluz) │
   └────────────────────────────────────┘
        [cam perfil] ← a la altura del lomo, con contraluz enfrente
```

---

## 4. Prototipo de UI (req. 1)

Se implementó dentro del repositorio (Laravel 13 + Inertia + React):

- **Autenticación con usuario y contraseña** (Laravel Fortify, que además ofrece 2FA). Usuario de demo: `inspector@imacasa.test`.
- **Tablero general (`/dashboard`)**: las 3 estaciones lado a lado con la última pieza, el veredicto, las piezas inspeccionadas hoy, los defectos, la tasa de defecto y el defecto más frecuente. Se refresca cada 5 s.
- **En vivo (`/live?station=PC08`)**:
  - selector de las 3 estaciones;
  - **imagen entrante** con el recuadro del defecto;
  - **veredicto OK/Defecto**, **tipo de defecto**, **confianza**, medición en mm (torcido y ondulado), modelo y latencia;
  - tira de las últimas 12 piezas;
  - catálogo de defectos de la estación con su viabilidad, para mostrar qué **no** detecta la cámara;
  - formulario de inspección manual para subir una foto.
  - Se actualiza cada 2 s por sondeo.
- **Historial (`/inspections`)**: se filtra por **estación, defecto, veredicto y rango de fechas**, con paginación y detalle de cada inspección.
- **El mismo defecto en dos estaciones.** "Desface de cacha" es **un solo registro** del catálogo, ligado a PC10 y PC12 por una tabla N:M.
  - En el filtro aparece como "Desface de cacha (PC10, PC12)".
  - Filtrar solo por ese defecto muestra los casos de ambas estaciones, con la estación en su columna.
  - Si además se elige una estación, el filtro se acota a ella.
  - Esto permite comparar en qué etapa nace el desface sin duplicar el catálogo.
- **Solo se reportan defectos que la cámara puede ver.** La API rechaza (422) un defecto de otra estación o uno marcado como "instrumento", como enconchado.

**¿Web o app? Web.** Las razones:

- **Quién la usa y desde dónde:** el inspector en la estación (tablet o PC fija junto al soporte), el supervisor de calidad en la oficina (PC) y la gerencia (celular).
- **Sin instalación:** las PCs de planta suelen no tener permisos de administrador, y en la web basta un navegador.
- **Un solo despliegue:** una actualización llega a las 3 estaciones a la vez.
- **La app no aporta nada aquí:** la cámara es industrial y está conectada a la PC de borde, no al dispositivo del usuario, y no se necesita trabajar sin conexión en el dispositivo.
- **Diseño responsivo:** la misma UI funciona en tablet y celular.

_Evidencia: capturas de login, tablero, en vivo e historial (completar)._

---

## 5. Servicio mock en Docker + túnel (req. 5)

Está en la carpeta `mock-service/`: FastAPI con **solo dos endpoints**. Swagger, ReDoc y `/openapi.json` están desactivados para que no haya más rutas expuestas.

```bash
cd mock-service
cp .env.example .env              # definir MOCK_PASSWORD
docker compose up -d --build      # levanta mock + cloudflared
docker compose logs tunnel        # copiar https://<algo>.trycloudflare.com
```

Las pruebas que hará el profesor:

```bash
curl -i https://<url>/health                       # 200 {"status":"ok"}
curl -i https://<url>/info                         # 401 + WWW-Authenticate: Basic
curl -i -u imacasa:<password> https://<url>/info   # 200 {equipo, estacion, version, timestamp}
```

- **Esquema de autenticación: HTTP Basic (RFC 7617) [10].**
  - Es el que el profesor puede probar directamente con `curl -u`, sin pasos previos para obtener un token.
  - Las credenciales viajan cifradas porque el túnel pone HTTPS.
  - Se comparan en tiempo constante (`secrets.compare_digest`).
  - Limitaciones: las credenciales se envían en cada petición y no expiran. En producción la API real usa un token *Bearer* por dispositivo y sesiones con Fortify para los usuarios.
- **Túnel: Cloudflare Quick Tunnel.** No requiere cuenta ni abrir puertos, y da HTTPS automático.
  - Limitación: la URL cambia si se reinicia el contenedor, así que debe quedar corriendo durante la clase.
  - Alternativas para una URL fija: un *named tunnel* con dominio propio, o el dominio estático gratuito de ngrok.
- **Validación local** (`mock-service/test_app.py`, 5 pruebas):
  - las tres pruebas del profesor dan 200, 401 y 200 con JSON;
  - una contraseña incorrecta da 401;
  - `/docs` da 404.

_Evidencia: Dockerfile, comando y capturas de las respuestas 200 y 401 (completar con la URL real)._

---

## Referencias (IEEE)

[1] K. Roth, L. Pemula, J. Zepeda, B. Schölkopf, T. Brox y P. Gehler, "Towards Total Recall in Industrial Anomaly Detection," en *Proc. IEEE/CVF CVPR*, 2022, pp. 14318–14328.
[2] P. Bergmann, M. Fauser, D. Sattlegger y C. Steger, "MVTec AD — A Comprehensive Real-World Dataset for Unsupervised Anomaly Detection," en *Proc. IEEE/CVF CVPR*, 2019, pp. 9592–9600.
[3] S. Akcay, D. Ameln, A. Vaidya, B. Lakshmanan, N. Ahuja y U. Genc, "Anomalib: A Deep Learning Library for Anomaly Detection," en *Proc. IEEE ICIP*, 2022.
[4] G. Jocher, A. Chaurasia y J. Qiu, "Ultralytics YOLOv8," 2023. [En línea]. Disponible: https://github.com/ultralytics/ultralytics
[5] K. Batzner, L. Heckler y R. König, "EfficientAD: Accurate Visual Anomaly Detection at Millisecond-Level Latencies," en *Proc. IEEE/CVF WACV*, 2024.
[6] T. Defard, A. Setkov, A. Loesch y R. Audigier, "PaDiM: a Patch Distribution Modeling Framework for Anomaly Detection and Localization," en *ICPR Workshops*, 2021.
[7] Z. Zhang, "A flexible new technique for camera calibration," *IEEE Trans. Pattern Anal. Mach. Intell.*, vol. 22, no. 11, pp. 1330–1334, 2000.
[8] K. Song y Y. Yan, "A noise robust method based on completed local binary patterns for hot-rolled steel strip surface defects," *Applied Surface Science*, vol. 285, pp. 858–864, 2013.
[9] X. Lv, F. Duan, J. Jiang, X. Fu y L. Gan, "Deep Metallic Surface Defect Detection: The New Benchmark and Detection Network," *Sensors*, vol. 20, no. 6, 1562, 2020.
[10] J. Reschke, "The 'Basic' HTTP Authentication Scheme," RFC 7617, IETF, 2015.
[11] Basler AG, "ace acA4112-20uc / acA2440-20gm — Product data sheets." [En línea]. Disponible: https://www.baslerweb.com
