r"""
Importiert automatisch georeferenzierte, freie Bilder von Wikimedia Commons
in den GeoTrace-Datensatz - über die offizielle, öffentliche MediaWiki-API
(kein Web-Scraping, keine Anmeldung nötig).

WICHTIG ZUR LIZENZPRÜFUNG: Es werden AUSSCHLIESSLICH Bilder heruntergeladen,
deren Lizenz eindeutig als frei erkannt wurde (CC0, Public Domain, CC-BY,
CC-BY-SA - jeweils ohne "NC"/Non-Commercial- oder "ND"/No-Derivatives-
Zusatz). Bilder mit unklarer oder eingeschränkter Lizenz werden übersprungen
(sicherer Standardfall: im Zweifel NICHT herunterladen). Für jedes
heruntergeladene Bild wird die Lizenz- und Autoreninformation automatisch
im Feld "license" gespeichert - beachte die jeweiligen
Namensnennungspflichten bei Weiterverwendung.

Es gibt zwei Suchmodi:

  1. Geosuche (--lat/--lon/--radius): findet Bilder in der Nähe eines
     Punktes, z.B. rund um eine Sehenswürdigkeit.
  2. Kategoriesuche (--category): findet Bilder innerhalb einer Wikimedia-
     Commons-Kategorie, z.B. "Category:Marienplatz".

Verwendung:
    # Bilder im Umkreis von 2 km um den Marienplatz München suchen (Vorschau):
    python -m scripts.import_wikimedia --lat 48.1374 --lon 11.5755 --radius 2000 --dry-run

    # Tatsächlich importieren, max. 30 Bilder:
    python -m scripts.import_wikimedia --lat 48.1374 --lon 11.5755 --radius 2000 --limit 30

    # Über eine Commons-Kategorie importieren:
    python -m scripts.import_wikimedia --category "Category:Eiffel_Tower" --limit 20

Hinweis zur Nutzungsrichtlinie: Die Wikimedia-API ist für angemessene,
nicht-automatisierte Massennutzung gedacht (siehe
https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy).
Dieses Skript sendet einen aussagekräftigen User-Agent und begrenzt
Anfragen mit einer kleinen Pause zwischen Downloads.

Nach dem Import wie gewohnt:
    python -m scripts.seed_database
"""
from __future__ import annotations

import argparse
import io
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.core.exceptions import InvalidImageError
from app.core.logging_config import configure_logging
from app.services.image_validation import validate_and_open_image
from scripts.dataset_utils import (
    IMAGES_DIR,
    METADATA_PATH,
    coordinates_in_range,
    has_entry,
    load_existing_entries,
    save_entries,
    strip_html,
)

logger = logging.getLogger(__name__)

COMMONS_API_URL = "https://commons.wikimedia.org/w/api.php"
COMMONS_USER_AGENT = "GeoTrace-Dataset-Import-Script/1.0 (lokales Entwicklungswerkzeug, kontakt: siehe README)"
REQUEST_DELAY_SECONDS = 0.5
MAX_RADIUS_METERS = 10_000  # API-seitiges Limit von Wikimedia Commons
MAX_LIMIT_PER_REQUEST = 500

SUPPORTED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}

# Nur eindeutig freie Lizenzen werden automatisch akzeptiert.
FREE_LICENSE_PATTERNS = [
    r"\bcc0\b",
    r"public domain",
    r"gemeinfrei",
    r"\bcc[\s-]?by(?:[\s-]?sa)?\b",  # CC BY, CC-BY, CC BY-SA, CC-BY-SA (ohne NC/ND)
]
REJECT_LICENSE_PATTERNS = [
    r"\bnc\b",
    r"non-?commercial",
    r"nichtkommerziell",
    r"\bnd\b",
    r"no-?derivs?",
    r"keine bearbeitung",
    r"all rights reserved",
    r"copyrighted",
    r"fair use",
]


# =============================================================================
# Reine, unabhängig testbare Hilfsfunktionen (siehe tests/test_import_wikimedia.py)
# =============================================================================

def is_free_license(license_short_name: Optional[str], usage_terms: Optional[str] = None) -> bool:
    """Prüft, ob eine Lizenzbezeichnung eindeutig als frei weiterverwendbar gilt.

    Bewusst konservativ: im Zweifel wird die Lizenz ABGELEHNT (kein Download).
    """
    combined = f"{license_short_name or ''} {usage_terms or ''}".lower()
    if not combined.strip():
        return False
    if any(re.search(pattern, combined) for pattern in REJECT_LICENSE_PATTERNS):
        return False
    return any(re.search(pattern, combined) for pattern in FREE_LICENSE_PATTERNS)


def extract_extmetadata_value(extmetadata: Dict[str, dict], key: str) -> Optional[str]:
    """Liest einen Wert aus dem verschachtelten 'extmetadata'-Feld der Commons-API."""
    field = extmetadata.get(key)
    if not field:
        return None
    return field.get("value")


def build_attribution_string(license_short: str, artist: Optional[str], page_url: str) -> str:
    """Erzeugt einen kompakten Attributionstext für das 'license'-Feld."""
    artist_clean = strip_html(artist) or "unbekannter Autor"
    return f"{license_short} — {artist_clean} — Quelle: {page_url}"


def parse_image_result(page: dict) -> Optional[dict]:
    """Wandelt ein einzelnes 'pages'-Element der Commons-API-Antwort in ein
    normalisiertes Dict um, oder None, falls Lizenz/Metadaten unzureichend sind.

    Von der eigentlichen HTTP-Kommunikation getrennt, damit diese Logik ohne
    echte Netzwerkzugriffe unit-testbar ist.
    """
    image_info_list = page.get("imageinfo")
    if not image_info_list:
        return None
    image_info = image_info_list[0]

    mime_type = image_info.get("mime")
    if mime_type not in SUPPORTED_MIME_TYPES:
        return None

    extmetadata = image_info.get("extmetadata", {})
    license_short = extract_extmetadata_value(extmetadata, "LicenseShortName")
    usage_terms = extract_extmetadata_value(extmetadata, "UsageTerms")
    artist = extract_extmetadata_value(extmetadata, "Artist")

    if not is_free_license(license_short, usage_terms):
        return None

    # Koordinaten: bevorzugt aus dem 'coordinates'-Prop (Location-Template),
    # alternativ aus der Geosuche selbst (page.get("lat")/("lon")) - wird vom
    # Aufrufer ggf. bereits vorbelegt.
    latitude = page.get("lat")
    longitude = page.get("lon")
    coordinates_field = page.get("coordinates")
    if (latitude is None or longitude is None) and coordinates_field:
        first_coord = coordinates_field[0]
        latitude = first_coord.get("lat")
        longitude = first_coord.get("lon")

    if latitude is None or longitude is None:
        return None
    if not coordinates_in_range(latitude, longitude):
        return None

    title = page.get("title", "")  # z.B. "File:Marienplatz_Munich.jpg"
    filename = title.split(":", 1)[-1] if ":" in title else title
    page_url = f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(title)}"

    return {
        "title": title,
        "filename": filename,
        "download_url": image_info.get("url"),
        "mime_type": mime_type,
        "latitude": float(latitude),
        "longitude": float(longitude),
        "license_short": license_short,
        "artist": artist,
        "page_url": page_url,
    }


# =============================================================================
# HTTP / API-Kommunikation
# =============================================================================

def _api_get(params: Dict[str, str]) -> dict:
    url = f"{COMMONS_API_URL}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": COMMONS_USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        import json as _json

        return _json.loads(response.read().decode("utf-8"))


def search_by_geolocation(latitude: float, longitude: float, radius_m: int, limit: int) -> List[dict]:
    """Sucht Bilder in der Nähe eines Punktes über die Commons-Geosuche."""
    params = {
        "action": "query",
        "generator": "geosearch",
        "ggscoord": f"{latitude}|{longitude}",
        "ggsradius": str(min(radius_m, MAX_RADIUS_METERS)),
        "ggsnamespace": "6",  # Namensraum "File"
        "ggslimit": str(min(limit, MAX_LIMIT_PER_REQUEST)),
        "prop": "imageinfo|coordinates",
        "iiprop": "url|mime|extmetadata",
        "iiextmetadatafilter": "LicenseShortName|UsageTerms|Artist",
        "format": "json",
    }
    data = _api_get(params)
    pages = data.get("query", {}).get("pages", {})
    results = []
    for page in pages.values():
        # Geosuche liefert page-eigene lat/lon direkt im 'coordinates'-Feld der Suche
        coord = page.get("coordinates")
        if coord:
            page["lat"] = coord[0].get("lat")
            page["lon"] = coord[0].get("lon")
        results.append(page)
    return results


def search_by_category(category: str, limit: int) -> List[dict]:
    """Sucht Bilder innerhalb einer Wikimedia-Commons-Kategorie."""
    if not category.lower().startswith("category:"):
        category = f"Category:{category}"
    params = {
        "action": "query",
        "generator": "categorymembers",
        "gcmtitle": category,
        "gcmtype": "file",
        "gcmlimit": str(min(limit, MAX_LIMIT_PER_REQUEST)),
        "prop": "imageinfo|coordinates",
        "iiprop": "url|mime|extmetadata",
        "iiextmetadatafilter": "LicenseShortName|UsageTerms|Artist",
        "format": "json",
    }
    data = _api_get(params)
    pages = data.get("query", {}).get("pages", {})
    return list(pages.values())


def download_image_bytes(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": COMMONS_USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


# =============================================================================
# Hauptprogramm
# =============================================================================

def import_wikimedia(
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    radius_m: int = 1000,
    category: Optional[str] = None,
    limit: int = 20,
    dry_run: bool = False,
) -> None:
    if category is None and (latitude is None or longitude is None):
        raise ValueError("Entweder --category ODER --lat/--lon müssen angegeben werden.")

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    existing_entries = load_existing_entries()
    logger.info("%d bestehende Einträge in locations.json gefunden.", len(existing_entries))

    if category:
        logger.info("Suche Bilder in Commons-Kategorie '%s' ...", category)
        raw_pages = search_by_category(category, limit)
    else:
        logger.info("Geosuche um (%.5f, %.5f), Radius %dm ...", latitude, longitude, radius_m)
        raw_pages = search_by_geolocation(latitude, longitude, radius_m, limit)

    logger.info("%d Treffer von der Commons-API erhalten. Prüfe Lizenzen ...", len(raw_pages))

    imported_count = 0
    skipped_license = 0
    skipped_no_coords = 0
    skipped_duplicate = 0
    new_entries: List[dict] = list(existing_entries)

    for page in raw_pages[:limit]:
        parsed = parse_image_result(page)
        if parsed is None:
            # Konnte nicht unterschieden werden, ob Lizenz oder Koordinaten
            # fehlten - grobe Zählung reicht hier für die Zusammenfassung.
            title = page.get("title", "unbekannt")
            image_info = (page.get("imageinfo") or [{}])[0]
            extmetadata = image_info.get("extmetadata", {})
            license_short = extract_extmetadata_value(extmetadata, "LicenseShortName")
            if not is_free_license(license_short, extract_extmetadata_value(extmetadata, "UsageTerms")):
                skipped_license += 1
                logger.debug("Übersprungen (Lizenz nicht eindeutig frei): %s (%s)", title, license_short)
            else:
                skipped_no_coords += 1
                logger.debug("Übersprungen (keine Koordinaten): %s", title)
            continue

        if has_entry(new_entries, "original_filename", parsed["title"]):
            skipped_duplicate += 1
            continue

        attribution = build_attribution_string(parsed["license_short"], parsed["artist"], parsed["page_url"])
        target_filename = None

        if not dry_run:
            try:
                raw_bytes = download_image_bytes(parsed["download_url"])
                # Wiederverwendung derselben Validierung wie bei Nutzer-Uploads:
                # stellt sicher, dass nur tatsächlich valide, unverdächtige
                # Bilddateien im Datensatz landen (Defense in Depth).
                image = validate_and_open_image(
                    raw_bytes, filename=parsed["filename"], content_type=parsed["mime_type"]
                )
                from scripts.dataset_utils import build_unique_filename

                target_filename = build_unique_filename(parsed["filename"], ".jpg")
                image.save(IMAGES_DIR / target_filename, "JPEG", quality=90)
            except InvalidImageError as exc:
                logger.warning("Heruntergeladenes Bild ungültig, übersprungen: %s (%s)", parsed["title"], exc)
                continue
            except (urllib.error.URLError, TimeoutError) as exc:
                logger.warning("Download fehlgeschlagen für '%s': %s", parsed["title"], exc)
                continue
            finally:
                time.sleep(REQUEST_DELAY_SECONDS)
        else:
            target_filename = "(dry-run, nicht heruntergeladen)"

        entry = {
            "filename": target_filename,
            "storage_path": target_filename,
            "latitude": parsed["latitude"],
            "longitude": parsed["longitude"],
            "location_name": None,
            "city": None,
            "country": None,
            "source": "Wikimedia Commons",
            "license": attribution,
            "original_filename": parsed["title"],
        }
        new_entries.append(entry)
        imported_count += 1
        logger.info(
            "[%s] %s -> %s (%.5f, %.5f) [%s]",
            "DRY-RUN" if dry_run else "OK",
            parsed["filename"],
            target_filename,
            parsed["latitude"],
            parsed["longitude"],
            parsed["license_short"],
        )

    if not dry_run and imported_count > 0:
        save_entries(new_entries)

    print(f"\n{'=' * 60}")
    print(f"{'VORSCHAU (dry-run)' if dry_run else 'Import abgeschlossen'} - Wikimedia Commons")
    print(f"{'=' * 60}")
    print(f"Importiert:                  {imported_count}")
    print(f"Übersprungen (Lizenz):       {skipped_license}")
    print(f"Übersprungen (keine Koord.): {skipped_no_coords}")
    print(f"Übersprungen (Duplikat):     {skipped_duplicate}")
    if not dry_run and imported_count > 0:
        print(f"\nlocations.json aktualisiert: {METADATA_PATH}")
        print(
            "Hinweis: Bitte die automatisch erfassten Lizenz-/Autoreninformationen "
            "im Feld 'license' vor einer Weiterverbreitung des Datensatzes prüfen."
        )
        print("\nNächster Schritt: python -m scripts.seed_database")


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Importiert automatisch lizenzfreie, georeferenzierte Bilder von Wikimedia Commons."
    )
    parser.add_argument("--lat", type=float, default=None, help="Breitengrad für die Geosuche.")
    parser.add_argument("--lon", type=float, default=None, help="Längengrad für die Geosuche.")
    parser.add_argument(
        "--radius", type=int, default=1000, help="Suchradius in Metern für die Geosuche (max. 10000, Standard 1000)."
    )
    parser.add_argument(
        "--category", type=str, default=None, help='Alternative: Wikimedia-Commons-Kategorie, z.B. "Category:Marienplatz".'
    )
    parser.add_argument("--limit", type=int, default=20, help="Maximale Anzahl zu importierender Bilder (Standard 20).")
    parser.add_argument(
        "--dry-run", action="store_true", help="Nur anzeigen, was importiert würde - kein Download, keine Änderungen."
    )
    return parser


if __name__ == "__main__":
    configure_logging("INFO")
    args = _build_arg_parser().parse_args()
    import_wikimedia(
        latitude=args.lat,
        longitude=args.lon,
        radius_m=args.radius,
        category=args.category,
        limit=args.limit,
        dry_run=args.dry_run,
    )
