FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MODEL_DIR=/app/models/current

WORKDIR /app

# No PyTorch at runtime: the backbone is served with ONNX Runtime.
COPY requirements.txt .
# Cache mount: wheels already downloaded survive a failed build (slow plant networks).
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --default-timeout=180 --retries 10 -r requirements.txt

COPY app ./app
# Backbone (ONNX) + promoted model (memory bank + model card): the service
# starts offline, nothing is downloaded on the plant network.
COPY models/backbone ./models/backbone
COPY models/current ./models/current

# Run as an unprivileged user
RUN useradd --create-home --uid 10001 appuser && mkdir -p /data/logs && chown appuser /data/logs
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
