"""
Regelbasierte Standortschätzung aus den Top-K-Ähnlichkeitstreffern.

WICHTIG (Phase-1-Beschränkung): Diese Schätzung ist bewusst einfach,
transparent und vollständig nachvollziehbar gehalten. Es kommen weder ein
LLM noch ein komplexes probabilistisches Modell zum Einsatz (beides ist
laut Projektplan erst für spätere Phasen vorgesehen). Stattdessen wird
ein einfacher, erklärbarer Algorithmus verwendet:

  1. Gewichteter geografischer Mittelpunkt aller Top-K-Treffer
     (Gewicht = visuelle Ähnlichkeit zum Anfragebild)
  2. Geografischer Streuradius dieser Treffer um den Mittelpunkt
  3. Ein Konfidenzwert, der sich aus zwei Faktoren zusammensetzt:
       a) Wie ähnlich ist der beste Treffer? (Top-1-Ähnlichkeit)
       b) Wie stark stimmen die Treffer geografisch überein? (kleiner
          Streuradius = hohe Übereinstimmung = mehr Vertrauen)
  4. Eine automatisch generierte Textbegründung (Template-basiert, KEIN
     LLM), die die obigen Faktoren für Menschen verständlich zusammenfasst
"""
from dataclasses import dataclass
from typing import List, Optional

from app.schemas.geo_image import LocationEstimateOut
from app.utils.geo_utils import haversine_distance, weighted_centroid

# Schwellenwerte für die qualitative Konfidenz-Einstufung
CONFIDENCE_THRESHOLD_HIGH = 0.75
CONFIDENCE_THRESHOLD_MEDIUM = 0.45

# Skalierungsfaktor für die geografische Übereinstimmung: bei einem
# Streuradius von GEO_AGREEMENT_SCALE_KM sinkt der Übereinstimmungswert
# bereits auf 0.5 (siehe _geo_agreement).
GEO_AGREEMENT_SCALE_KM = 50.0

# Gewichtung von visueller Ähnlichkeit vs. geografischer Übereinstimmung
# bei der Berechnung des Gesamt-Konfidenzwerts.
SIMILARITY_WEIGHT = 0.6
GEO_AGREEMENT_WEIGHT = 0.4


@dataclass
class MatchInfo:
    """Kompakte, für die Schätzung relevante Informationen zu einem Treffer."""

    id: int
    filename: str
    latitude: float
    longitude: float
    location_name: str
    country: Optional[str]
    similarity: float


def _confidence_label(confidence: float) -> str:
    """Übersetzt einen numerischen Konfidenzwert in eine sprachliche Einstufung."""
    if confidence >= CONFIDENCE_THRESHOLD_HIGH:
        return "hoch"
    if confidence >= CONFIDENCE_THRESHOLD_MEDIUM:
        return "mittel"
    return "niedrig"


def _geo_agreement(radius_km: float) -> float:
    """Berechnet einen Übereinstimmungswert (0-1) aus dem Streuradius.

    Je kleiner der Radius (d.h. je näher die Treffer geografisch
    beieinanderliegen), desto höher der Wert. Verwendet eine einfache
    Kehrwert-Dämpfung: agreement = 1 / (1 + radius_km / SCALE).
    """
    return 1.0 / (1.0 + radius_km / GEO_AGREEMENT_SCALE_KM)


def _most_common_location(matches: List[MatchInfo]) -> str:
    """Ermittelt den unter den Treffern am häufigsten vorkommenden Ortsnamen."""
    counts: dict[str, int] = {}
    for match in matches:
        key = match.location_name or "Unbekannt"
        counts[key] = counts.get(key, 0) + 1
    return max(counts.items(), key=lambda kv: kv[1])[0]


def estimate_location(matches: List[MatchInfo]) -> LocationEstimateOut:
    """Erstellt eine erste Standortschätzung samt Begründung aus den Top-K-Treffern.

    Args:
        matches: Liste der Ähnlichkeitstreffer (bereits mit Geokoordinaten
            und Ähnlichkeitswerten angereichert).

    Returns:
        Eine LocationEstimateOut-Instanz mit geschätzten Koordinaten,
        Konfidenzwert, Streuradius und einer für Menschen lesbaren
        Begründung.

    Raises:
        ValueError: Wenn die Trefferliste leer ist.
    """
    if not matches:
        raise ValueError("estimate_location benötigt mindestens einen Treffer.")

    sorted_matches = sorted(matches, key=lambda m: m.similarity, reverse=True)
    top_match = sorted_matches[0]

    weighted_points = [(m.latitude, m.longitude, max(m.similarity, 0.0)) for m in sorted_matches]
    centroid_lat, centroid_lon = weighted_centroid(weighted_points)

    distances_from_centroid = [
        haversine_distance(centroid_lat, centroid_lon, m.latitude, m.longitude) for m in sorted_matches
    ]
    radius_km = max(distances_from_centroid) if distances_from_centroid else 0.0

    geo_agreement = _geo_agreement(radius_km)
    top1_similarity = max(0.0, min(1.0, top_match.similarity))

    confidence = SIMILARITY_WEIGHT * top1_similarity + GEO_AGREEMENT_WEIGHT * geo_agreement
    confidence = round(max(0.0, min(1.0, confidence)), 4)
    label = _confidence_label(confidence)

    dominant_location = _most_common_location(sorted_matches)

    reasoning = (
        f"Die Schätzung basiert auf den {len(sorted_matches)} ähnlichsten Bildern aus der "
        f"Referenzdatenbank. Der beste Treffer ('{top_match.location_name}') erreichte eine "
        f"visuelle Ähnlichkeit von {top1_similarity:.1%} (DINOv2-Embedding-Vergleich mittels "
        f"Kosinus-Ähnlichkeit). Die Top-{len(sorted_matches)}-Treffer liegen innerhalb eines "
        f"geografischen Radius von etwa {radius_km:.1f} km um den geschätzten Punkt, was für "
        f"ein {label}es Vertrauen in die Schätzung spricht. Die am häufigsten vertretene Region "
        f"unter den Treffern ist '{dominant_location}'. Hinweis: Diese Schätzung basiert "
        f"ausschließlich auf visueller Bildähnlichkeit zu bekannten Referenzbildern und stellt "
        f"keine verifizierte, forensische Standortbestimmung dar."
    )

    return LocationEstimateOut(
        latitude=round(centroid_lat, 6),
        longitude=round(centroid_lon, 6),
        confidence=confidence,
        confidence_label=label,
        radius_km=round(radius_km, 2),
        reasoning=reasoning,
        supporting_matches=len(sorted_matches),
    )
