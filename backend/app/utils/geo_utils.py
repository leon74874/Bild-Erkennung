"""
Geografische Hilfsfunktionen.

Enthält die Haversine-Formel zur Berechnung von Großkreisdistanzen sowie
eine einfache gewichtete Mittelpunktsberechnung, die von
app/services/location_estimator.py für die Standortschätzung verwendet
werden.
"""
import math
from typing import Iterable, Tuple

# Mittlerer Erdradius in Kilometern (IUGG-Wert)
EARTH_RADIUS_KM = 6371.0088


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Berechnet die Großkreisdistanz zwischen zwei Punkten auf der Erdoberfläche.

    Args:
        lat1, lon1: Breiten-/Längengrad des ersten Punktes (Dezimalgrad).
        lat2, lon2: Breiten-/Längengrad des zweiten Punktes (Dezimalgrad).

    Returns:
        Die Distanz zwischen beiden Punkten in Kilometern.
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return EARTH_RADIUS_KM * c


def weighted_centroid(points: Iterable[Tuple[float, float, float]]) -> Tuple[float, float]:
    """Berechnet einen gewichteten Mittelpunkt aus mehreren (lat, lon, weight)-Tupeln.

    Es handelt sich um eine vereinfachte gewichtete arithmetische Mittelung
    von Breiten- und Längengraden. Für die in Phase 1 relevanten,
    geografisch typischerweise nicht extrem verstreuten Treffermengen ist
    dies ausreichend genau. Bei sehr großer Streuung (z.B. Treffer nahe
    der Datumsgrenze bei 180°/-180° Länge oder in Poläquator-Nähe) liefert
    dieses vereinfachte Verfahren jedoch verzerrte Ergebnisse - eine
    korrektere sphärische Mittelung (über kartesische 3D-Koordinaten) ist
    als Verbesserung für eine spätere Phase vorgesehen.

    Args:
        points: Iterable von (latitude, longitude, weight)-Tupeln. Das
            Gewicht sollte nicht-negativ sein (z.B. eine Ähnlichkeit).

    Returns:
        Tuple (latitude, longitude) des gewichteten Mittelpunkts.

    Raises:
        ValueError: Wenn keine Punkte übergeben wurden.
    """
    points = list(points)
    if not points:
        raise ValueError("weighted_centroid benötigt mindestens einen Punkt.")

    total_weight = sum(weight for _, _, weight in points)

    if total_weight <= 0:
        # Fallback: Falls alle Gewichte 0 oder negativ sind, wird der
        # ungewichtete arithmetische Mittelwert verwendet, um eine Division
        # durch 0 zu vermeiden.
        lat = sum(p[0] for p in points) / len(points)
        lon = sum(p[1] for p in points) / len(points)
        return lat, lon

    lat = sum(p[0] * p[2] for p in points) / total_weight
    lon = sum(p[1] * p[2] for p in points) / total_weight
    return lat, lon
