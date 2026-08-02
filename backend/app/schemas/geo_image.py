"""
Pydantic-Schemas (DTOs) für die GeoTrace-API.

Diese Modelle definieren die exakte Struktur der JSON-Antworten und
sorgen für automatische Validierung sowie die OpenAPI-Dokumentation
(sichtbar unter /docs).
"""
from typing import List, Optional

from pydantic import BaseModel, Field


class MatchResult(BaseModel):
    """Ein einzelner Treffer aus der Ähnlichkeitssuche."""

    id: int = Field(..., description="Datenbank-ID des Referenzbildes.")
    filename: str = Field(..., description="Ursprünglicher Dateiname des Referenzbildes.")
    image_url: str = Field(..., description="Relative URL, unter der das Bild abrufbar ist (/media/...).")
    latitude: float = Field(..., description="Breitengrad des Referenzbildes.")
    longitude: float = Field(..., description="Längengrad des Referenzbildes.")
    location_name: Optional[str] = Field(None, description="Name des Ortes/der Sehenswürdigkeit.")
    city: Optional[str] = None
    country: Optional[str] = None
    similarity: float = Field(
        ..., ge=-1.0, le=1.0, description="Kosinus-Ähnlichkeit zum Anfragebild (-1 bis 1, höher = ähnlicher)."
    )
    source: Optional[str] = Field(None, description="Herkunft/Quelle des Referenzbildes.")
    license: Optional[str] = Field(None, description="Lizenzinformation des Referenzbildes.")


class LocationEstimateOut(BaseModel):
    """Die aus den Top-K-Treffern abgeleitete Standortschätzung."""

    latitude: float = Field(..., description="Geschätzter Breitengrad.")
    longitude: float = Field(..., description="Geschätzter Längengrad.")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Konfidenzwert zwischen 0 und 1.")
    confidence_label: str = Field(..., description="Qualitative Einstufung: 'hoch', 'mittel' oder 'niedrig'.")
    radius_km: float = Field(..., description="Geografischer Streuradius der Top-K-Treffer in Kilometern.")
    reasoning: str = Field(..., description="Regelbasierte, textuelle Begründung der Schätzung.")
    supporting_matches: int = Field(..., description="Anzahl der Treffer, auf denen die Schätzung basiert.")


class LocateResponse(BaseModel):
    """Antwortstruktur des /api/v1/locate-Endpunkts."""

    matches: List[MatchResult]
    location_estimate: LocationEstimateOut
    processing_time_ms: float = Field(..., description="Gesamtverarbeitungszeit in Millisekunden.")


class HealthResponse(BaseModel):
    """Antwortstruktur des /health-Endpunkts."""

    status: str
    database: str
    vector_index_size: int
    embedding_model: str
