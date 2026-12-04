FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    MODEL_DIR=/srv/models/superficie-1.1.0-marcas-piloto
WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY models/ models/
COPY params.yaml .

RUN useradd -m svc && mkdir -p logs && chown svc logs
USER svc
EXPOSE 8000
HEALTHCHECK --interval=10s --start-period=10s --timeout=3s --retries=3 \
  CMD python -c "import json, urllib.request; assert json.load(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2))['model_loaded']"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
