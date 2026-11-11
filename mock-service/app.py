"""Mock service for checkpoint 1 (IMACASA - PC08 Enderezado).

Exactly two endpoints:
  GET /health  -> 200 {"status": "ok"}            (no authentication)
  GET /info    -> 401 without credentials
               -> 200 {equipo, estacion, version, timestamp} with HTTP Basic

The interactive docs (/docs, /redoc, /openapi.json) are disabled on purpose so
that the public surface is only these two routes.
"""

import os
import secrets
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

TEAM = os.getenv("TEAM_NAME", "Sofás")
STATION = os.getenv("STATION", "PC08 - Enderezado")
VERSION = os.getenv("APP_VERSION", "1.0.0")
USERNAME = os.getenv("MOCK_USER", "imacasa")
PASSWORD = os.getenv("MOCK_PASSWORD", "")

app = FastAPI(
    title="IMACASA PC08 mock",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

security = HTTPBasic(auto_error=False)


def require_credentials(
    credentials: HTTPBasicCredentials | None = Depends(security),
) -> str:
    """HTTP Basic auth with constant-time comparison."""
    valid = (
        credentials is not None
        and PASSWORD != ""
        and secrets.compare_digest(credentials.username.encode(), USERNAME.encode())
        and secrets.compare_digest(credentials.password.encode(), PASSWORD.encode())
    )
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers={"WWW-Authenticate": 'Basic realm="imacasa"'},
        )
    return credentials.username


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/info")
def info(_: str = Depends(require_credentials)) -> dict:
    return {
        "equipo": TEAM,
        "estacion": STATION,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
