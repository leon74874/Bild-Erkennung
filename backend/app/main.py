"""
GeoTrace FastAPI-Hauptanwendung.

Verantwortlichkeiten dieses Moduls:
  - Anwendung initialisieren und konfigurieren
  - Logging beim Start einrichten
  - CORS für das Frontend erlauben
  - Sicherheits-Header setzen
  - Rate-Limiting aktivieren
  - Globale Exception-Handler registrieren (verhindert das Durchsickern
    interner Stacktraces an Clients - Sicherheits-Best-Practice)
  - Statische Auslieferung der Referenzbilder unter /media
  - Router (health, locate) einbinden
"""
import logging
import os

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from slowapi import _rate_limit_exceeded_handler

from app.api.routes import health, locate
from app.core.config import get_settings
from app.core.exceptions import GeoTraceError
from app.core.logging_config import configure_logging
from app.core.rate_limiter import limiter

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    description=(
        "GeoTrace - Open-Source-Prototyp zur Schätzung des Aufnahmeortes von Bildern "
        "anhand visueller Ähnlichkeit zu georeferenzierten Referenzbildern. "
        "Phase 1: Upload, Embedding, Ähnlichkeitssuche, erste Standortschätzung."
    ),
    version="0.1.0",
)

# --- Rate Limiting (slowapi) ---
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# --- CORS: nur konfigurierte Frontend-Origins dürfen die API aufrufen ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Setzt grundlegende Sicherheits-Header auf jeder Antwort."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(GeoTraceError)
async def geotrace_exception_handler(request: Request, exc: GeoTraceError) -> JSONResponse:
    """Auffangnetz für anwendungsspezifische Fehler, die nicht bereits in
    einer Route explizit in eine HTTPException übersetzt wurden."""
    logger.warning("GeoTraceError: %s", exc)
    return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Fängt wirklich alle unerwarteten Fehler ab.

    Wichtig für die Sicherheit: Der vollständige Stacktrace landet im
    Server-Log (zur Fehlersuche durch Entwickler), dem Client wird jedoch
    nur eine generische Fehlermeldung ohne interne Details zurückgegeben,
    um kein Informationsleck zu erzeugen.
    """
    logger.exception("Unbehandelte Ausnahme bei %s %s", request.method, request.url)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Ein interner Serverfehler ist aufgetreten."},
    )


# --- Statische Auslieferung der Referenzbilder (für Frontend-Thumbnails) ---
os.makedirs(settings.media_root, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_root), name="media")

# --- Router einbinden ---
app.include_router(health.router)
app.include_router(locate.router)


@app.get("/", tags=["root"])
async def root() -> dict:
    """Einfacher Root-Endpunkt mit grundlegenden API-Informationen."""
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
    }
