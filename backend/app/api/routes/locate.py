"""
Der zentrale Endpunkt der GeoTrace-API: /api/v1/locate.

Ablauf pro Anfrage:
  1. Hochgeladenes Bild validieren (Typ, Größe, tatsächliche Dekodierbarkeit)
  2. Visuelles Embedding mittels DINOv2 erzeugen
  3. Ähnlichste Referenzbilder im Vektorindex suchen (FAISS/NumPy)
  4. Zugehörige Geo-Metadaten aus der Datenbank laden
  5. Regelbasierte Standortschätzung mit Begründung berechnen
  6. Alles gebündelt als JSON zurückgeben
"""

import logging
import time
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.api import deps
from app.core.config import get_settings
from app.core.exceptions import EmbeddingGenerationError, InvalidImageError
from app.core.rate_limiter import limiter
from app.db import crud
from app.schemas.geo_image import LocateResponse, MatchResult
from app.services.embedding_service import EmbeddingService
from app.services.image_validation import validate_and_open_image
from app.services.location_estimator import MatchInfo, estimate_location
from app.services.vector_index_service import VectorIndexService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["locate"])


@router.post("/locate", response_model=LocateResponse)
@limiter.limit(get_settings().rate_limit_locate)
async def locate_image(
    request: Request,  # von slowapi für die Rate-Limit-Erkennung benötigt
    file: UploadFile = File(..., description="Hochzuladendes Bild (JPEG, PNG oder WEBP)."),
    top_k: int = Query(5, ge=1, le=20, description="Anzahl der ähnlichsten Treffer."),
    db: Session = Depends(deps.get_db),
    embedding_service: EmbeddingService = Depends(deps.get_embedding_service),
    vector_index: VectorIndexService = Depends(deps.get_vector_index_service),
) -> LocateResponse:
    """Schätzt den Aufnahmeort eines hochgeladenen Bildes anhand visueller
    Ähnlichkeit zu einer Datenbank georeferenzierter Referenzbilder."""
    start_time = time.perf_counter()

    if vector_index.size() == 0:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Der Vektorindex ist leer. Bitte zunächst die Datenbank mit "
                "Referenzbildern befüllen (siehe backend/scripts/seed_database.py "
                "bzw. docs/Installation.md)."
            ),
        )

    # --- Schritt 1: Bild validieren ---
    try:
        raw_bytes = await file.read()
        image = validate_and_open_image(
            raw_bytes, filename=file.filename or "upload", content_type=file.content_type or ""
        )
    except InvalidImageError as exc:
        logger.warning("Ungültiges Bild abgelehnt: %s", exc)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    # --- Schritt 2: Embedding erzeugen ---
    try:
        query_embedding = embedding_service.generate_embedding(image)
    except EmbeddingGenerationError as exc:
        logger.error("Embedding-Erzeugung fehlgeschlagen: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Das ML-Modell konnte nicht verwendet werden: {exc}",
        ) from exc

    # --- Schritt 3: Ähnlichkeitssuche ---
    search_results = vector_index.search(query_embedding, top_k=top_k)

    # --- Schritt 4: Metadaten aus der Datenbank anreichern ---
    matches: List[MatchResult] = []
    match_infos: List[MatchInfo] = []

    for faiss_id, similarity in search_results:
        db_image = crud.get_image_by_faiss_id(db, faiss_id)
        if db_image is None:
            # Kann auftreten, wenn Index und DB nicht synchron sind (z.B.
            # nach manuellen Eingriffen) - wird übersprungen statt die
            # gesamte Anfrage fehlschlagen zu lassen.
            logger.warning(
                "FAISS-ID %s ohne zugehörigen Datenbankeintrag gefunden - übersprungen.", faiss_id
            )
            continue

        match_infos.append(
            MatchInfo(
                id=db_image.id,
                filename=db_image.filename,
                latitude=db_image.latitude,
                longitude=db_image.longitude,
                location_name=db_image.location_name or "Unbekannt",
                country=db_image.country,
                similarity=similarity,
            )
        )
        matches.append(
            MatchResult(
                id=db_image.id,
                filename=db_image.filename,
                image_url=f"/media/{db_image.storage_path}",
                latitude=db_image.latitude,
                longitude=db_image.longitude,
                location_name=db_image.location_name,
                city=db_image.city,
                country=db_image.country,
                similarity=round(similarity, 4),
                source=db_image.source,
                license=db_image.license,
            )
        )

    if not match_infos:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Es konnten keine passenden Treffer in der Datenbank gefunden werden.",
        )

    # --- Schritt 5: Standortschätzung ---
    estimate = estimate_location(match_infos)

    elapsed_ms = (time.perf_counter() - start_time) * 1000
    logger.info(
        "Anfrage verarbeitet: %d Treffer, Konfidenz=%s, Dauer=%.1fms",
        len(matches),
        estimate.confidence_label,
        elapsed_ms,
    )

    return LocateResponse(
        matches=matches,
        location_estimate=estimate,
        processing_time_ms=round(elapsed_ms, 2),
    )
