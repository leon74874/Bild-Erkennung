"""
Health-Check-Endpunkt.

Wird u.a. vom Docker-HEALTHCHECK und für manuelles Debugging verwendet,
um zu prüfen, ob Datenbank und Vektorindex erreichbar bzw. befüllt sind
- ohne dabei das (potenziell schwergewichtige) ML-Modell zu laden.
"""
import logging

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import get_settings
from app.schemas.geo_image import HealthResponse
from app.services.vector_index_service import VectorIndexService

logger = logging.getLogger(__name__)
router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    db: Session = Depends(deps.get_db),
    vector_index: VectorIndexService = Depends(deps.get_vector_index_service),
) -> HealthResponse:
    """Prüft die Erreichbarkeit von Datenbank und Vektorindex.

    Lädt bewusst NICHT das ML-Embedding-Modell, damit dieser Endpunkt
    auch während eines noch laufenden Modell-Downloads sofort und schnell
    antwortet.
    """
    settings = get_settings()

    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - defensiver Fallback
        logger.error("Datenbank-Healthcheck fehlgeschlagen: %s", exc)
        db_status = "error"

    return HealthResponse(
        status="ok" if db_status == "ok" else "degraded",
        database=db_status,
        vector_index_size=vector_index.size(),
        embedding_model=settings.embedding_model_name,
    )
