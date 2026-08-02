"""
Gemeinsame Hilfsfunktionen für die Datensatz-Import-Skripte
(import_photos.py, import_wikimedia.py).

Bewusst ohne zusätzliche Drittanbieter-Abhängigkeiten (nur Python-
Standardbibliothek) implementiert, um die ohnehin schon
installationsintensive requirements.txt nicht weiter zu belasten.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
IMAGES_DIR = DATA_DIR / "images"
METADATA_PATH = DATA_DIR / "locations.json"

# Nominatim-Nutzungsrichtlinien: max. 1 Anfrage/Sekunde, eigener
# User-Agent erforderlich. Siehe:
# https://operations.osmfoundation.org/policies/nominatim/
NOMINATIM_REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
NOMINATIM_USER_AGENT = "GeoTrace-Dataset-Import-Script/1.0 (lokales Entwicklungswerkzeug, kein Bulk-Betrieb)"
NOMINATIM_MIN_DELAY_SECONDS = 1.1


# =============================================================================
# Dateinamen
# =============================================================================

def sanitize_stem(original_name: str) -> str:
    """Erzeugt einen dateisystemsicheren, lesbaren Namensstamm aus einem Originalnamen."""
    stem = Path(original_name).stem
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")
    return safe[:40] if safe else "bild"


def build_unique_filename(original_name: str, suffix: str) -> str:
    """Erzeugt einen eindeutigen, aber noch lesbaren Zieldateinamen.

    Im Gegensatz zu den rein zufälligen UUID-Namen für Nutzer-Uploads
    (siehe app/services/image_validation.py) bleibt hier ein Teil des
    Originalnamens erhalten, um die manuelle Nachbearbeitung von
    locations.json zu erleichtern.
    """
    safe_stem = sanitize_stem(original_name)
    unique_suffix = uuid.uuid4().hex[:8]
    clean_suffix = suffix.lower() if suffix.startswith(".") else f".{suffix.lower()}"
    return f"{safe_stem}_{unique_suffix}{clean_suffix}"


# =============================================================================
# locations.json - Laden, Speichern, Zusammenführen
# =============================================================================

def load_existing_entries(path: Path = METADATA_PATH) -> List[dict]:
    """Lädt die bestehende locations.json (oder eine leere Liste, falls sie noch nicht existiert)."""
    if not path.exists():
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_entries(entries: List[dict], path: Path = METADATA_PATH) -> None:
    """Speichert die Einträge als locations.json (überschreibt die Datei vollständig)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)


def merge_entry(existing_entries: List[dict], new_entry: dict, dedup_key: str = "original_filename") -> Tuple[List[dict], bool]:
    """Fügt einen neuen Eintrag hinzu, sofern nicht bereits ein Eintrag mit
    demselben Wert im Feld `dedup_key` existiert.

    Returns:
        (aktualisierte Liste, war_bereits_vorhanden)
    """
    if has_entry(existing_entries, dedup_key, new_entry.get(dedup_key)):
        return existing_entries, True
    return existing_entries + [new_entry], False


def has_entry(entries: List[dict], dedup_key: str, value: object) -> bool:
    """Prüft, ob bereits ein Eintrag mit dem gegebenen Wert im Feld `dedup_key` existiert."""
    if value is None:
        return False
    return any(entry.get(dedup_key) == value for entry in entries)


# =============================================================================
# Reverse-Geocoding (optional, für automatische Orts-/Stadt-/Land-Erkennung)
# =============================================================================

def reverse_geocode(latitude: float, longitude: float) -> dict:
    """Fragt OpenStreetMap Nominatim nach Ortsname, Stadt und Land für
    gegebene Koordinaten an (best effort - liefert bei Fehlern ein leeres Dict).

    Der Aufrufer ist dafür verantwortlich, zwischen Aufrufen mindestens
    NOMINATIM_MIN_DELAY_SECONDS zu warten (Nominatim-Nutzungsrichtlinien).
    """
    params = {
        "format": "jsonv2",
        "lat": f"{latitude:.6f}",
        "lon": f"{longitude:.6f}",
        "zoom": "16",
        "addressdetails": "1",
    }
    url = f"{NOMINATIM_REVERSE_URL}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": NOMINATIM_USER_AGENT})

    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        logger.warning("Reverse-Geocoding fehlgeschlagen für (%.5f, %.5f): %s", latitude, longitude, exc)
        return {}

    address = data.get("address", {})
    city = address.get("city") or address.get("town") or address.get("village") or address.get("county")
    country = address.get("country")
    location_name = data.get("name") or address.get("suburb") or address.get("road") or city

    return {"location_name": location_name, "city": city, "country": country}


# =============================================================================
# Sonstige Hilfsfunktionen
# =============================================================================

def strip_html(text: Optional[str]) -> Optional[str]:
    """Entfernt einfache HTML-Tags aus einem Text (z.B. Wikimedia-Autorenfeldern,
    die oft verlinkten HTML-Code enthalten)."""
    if not text:
        return None
    cleaned = re.sub(r"<[^>]+>", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or None


def coordinates_in_range(latitude: float, longitude: float) -> bool:
    """Prüft, ob Koordinaten im gültigen Wertebereich liegen."""
    return -90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0
