r"""
Importiert eigene Fotos automatisiert in den GeoTrace-Datensatz.

Unterstützt ZWEI Quellen für GPS-Koordinaten (in dieser Reihenfolge geprüft):

  1. **Google-Takeout-Begleitdateien** (`*.json` neben dem Bild, siehe
     Abschnitt "Google Takeout" unten) - wird zuerst geprüft, da Google
     beim Verarbeiten von Fotos gelegentlich die EXIF-Daten im Bild selbst
     verändert/entfernt, die Koordinaten aber zuverlässig in der
     Begleitdatei erhalten bleiben.
  2. **EXIF-GPS-Metadaten direkt im Bild** (Standardfall bei Fotos, die
     direkt von einer Kamera/einem Smartphone stammen, z.B. per USB-Kabel
     übertragen).

=============================================================================
GOOGLE FOTOS: So kommst du an deine eigenen, georeferenzierten Fotos
=============================================================================
Ein direkter, automatisierter Zugriff auf deine BESTEHENDE Google-Fotos-
Bibliothek per API ist seit einer Google-Richtlinienänderung vom
31. März 2025 NICHT MEHR möglich (die Google Photos Library API erlaubt
seitdem nur noch Zugriff auf Inhalte, die von der jeweiligen App selbst
hochgeladen wurden - siehe
https://developers.googleblog.com/en/google-photos-picker-api-launch-and-library-api-updates/).

Der zuverlässige Weg ist **Google Takeout**:

  1. Browser öffnen: https://takeout.google.com
  2. Mit deinem Google-Konto anmelden.
  3. "Alle deaktivieren" klicken, dann nur **"Google Fotos"** aktivieren.
  4. Optional auf "Alle Fotoalben enthalten" klicken, um bestimmte Alben
     ein-/auszuschließen.
  5. Unten "Nächster Schritt" klicken.
  6. Exportart: ".zip", Dateigröße z.B. "2 GB" (bei sehr großen
     Bibliotheken werden mehrere ZIP-Dateien erzeugt).
  7. "Export erstellen" klicken. Google benötigt je nach Bibliotheksgröße
     einige Minuten bis Stunden; du erhältst eine E-Mail, sobald der
     Export bereitsteht.
  8. Die ZIP-Datei(en) herunterladen und in einen lokalen Ordner
     entpacken (z.B. "C:\Users\Name\Downloads\Takeout\Google Fotos").
  9. Dieses Skript direkt auf den entpackten Ordner anwenden (siehe
     Verwendung unten, --recursive verwenden, da Takeout Unterordner pro
     Album/Jahr anlegt).

Jedes Foto liegt im Takeout-Export als Bilddatei UND als zugehörige JSON-
Datei vor (z.B. "IMG_1234.jpg" + "IMG_1234.jpg.supplemental-metadata.json"),
letztere enthält u.a. das Feld "geoData" mit latitude/longitude - genau
diese Datei wertet dieses Skript automatisch aus.

=============================================================================
WICHTIGER HINWEIS zu Messenger-Fotos
=============================================================================
Über Messenger-Apps (WhatsApp, Telegram, Instagram etc.) verschickte
Fotos haben ihre EXIF-Daten (inkl. GPS) in aller Regel bereits verloren,
da diese Dienste sie beim Hochladen entfernen. Für dieses Skript werden
daher entweder Google-Takeout-Exporte oder Originaldateien direkt von der
Kamera/dem Smartphone benötigt.

Verwendung:
    # Nur scannen und Vorschau anzeigen, nichts verändern:
    python -m scripts.import_photos --source-dir "C:\Pfad\Fotos" --dry-run

    # Tatsächlich importieren (Koordinaten aus EXIF/Takeout-JSON):
    python -m scripts.import_photos --source-dir "C:\Pfad\Fotos"

    # Google-Takeout-Export (mit Unterordnern) importieren:
    python -m scripts.import_photos --source-dir "C:\Pfad\Takeout\Google Fotos" --recursive

    # Mit automatischer Orts-/Stadt-/Land-Erkennung via OpenStreetMap:
    python -m scripts.import_photos --source-dir "C:\Pfad\Fotos" --reverse-geocode

Nach dem Import wie gewohnt:
    python -m scripts.seed_database
"""
from __future__ import annotations

import argparse
import json
import logging
import shutil
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import ExifTags, Image, UnidentifiedImageError

from app.core.logging_config import configure_logging
from scripts.dataset_utils import (
    IMAGES_DIR,
    METADATA_PATH,
    NOMINATIM_MIN_DELAY_SECONDS,
    build_unique_filename,
    coordinates_in_range,
    load_existing_entries,
    merge_entry,
    reverse_geocode,
    save_entries,
)

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

TAKEOUT_SIDECAR_SUFFIXES = [".supplemental-metadata.json", ".suppl.json", ".json"]


def _dms_to_decimal(dms: Tuple[float, float, float], ref: str) -> float:
    """Wandelt eine EXIF-GPS-Angabe (Grad, Minuten, Sekunden) in Dezimalgrad um."""
    degrees, minutes, seconds = dms
    decimal = float(degrees) + float(minutes) / 60.0 + float(seconds) / 3600.0
    if ref in ("S", "W"):
        decimal = -decimal
    return decimal


def _parse_gps_ifd(gps_data: Dict[str, object]) -> Optional[Tuple[float, float]]:
    """Extrahiert (latitude, longitude) aus einem bereits aufgelösten GPS-IFD-Dict."""
    lat = gps_data.get("GPSLatitude")
    lat_ref = gps_data.get("GPSLatitudeRef")
    lon = gps_data.get("GPSLongitude")
    lon_ref = gps_data.get("GPSLongitudeRef")

    if lat is None or lon is None or not lat_ref or not lon_ref:
        return None

    try:
        latitude = _dms_to_decimal(tuple(lat), str(lat_ref))
        longitude = _dms_to_decimal(tuple(lon), str(lon_ref))
    except (TypeError, ValueError, ZeroDivisionError):
        return None

    if not coordinates_in_range(latitude, longitude):
        return None

    return latitude, longitude


def _parse_takeout_geodata(geo_data: Dict[str, object]) -> Optional[Tuple[float, float]]:
    """Extrahiert (latitude, longitude) aus dem 'geoData'-Feld einer
    Google-Takeout-Begleitdatei. Google befüllt geoData bei Fotos OHNE
    hinterlegten Standort mit latitude=0.0 und longitude=0.0 - dieser
    Sonderfall wird als "keine Daten vorhanden" behandelt."""
    try:
        latitude = float(geo_data.get("latitude", 0.0))
        longitude = float(geo_data.get("longitude", 0.0))
    except (TypeError, ValueError):
        return None

    if latitude == 0.0 and longitude == 0.0:
        return None
    if not coordinates_in_range(latitude, longitude):
        return None

    return latitude, longitude


def find_takeout_sidecar(image_path: Path) -> Optional[Path]:
    """Sucht nach einer zum Bild gehörenden Google-Takeout-JSON-Begleitdatei."""
    for suffix in TAKEOUT_SIDECAR_SUFFIXES:
        candidate = image_path.parent / f"{image_path.name}{suffix}"
        if candidate.exists():
            return candidate
    return None


def extract_coordinates_from_takeout(image_path: Path) -> Optional[Tuple[float, float]]:
    """Liest Koordinaten aus einer Google-Takeout-Begleitdatei, falls vorhanden."""
    sidecar_path = find_takeout_sidecar(image_path)
    if sidecar_path is None:
        return None
    try:
        with open(sidecar_path, "r", encoding="utf-8") as f:
            sidecar_data = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        logger.debug("Konnte Takeout-Begleitdatei '%s' nicht lesen: %s", sidecar_path.name, exc)
        return None

    geo_data = sidecar_data.get("geoData") or sidecar_data.get("geoDataExif")
    if not geo_data:
        return None
    return _parse_takeout_geodata(geo_data)


def extract_gps_coordinates_from_exif(image_path: Path) -> Optional[Tuple[float, float]]:
    """Öffnet ein Bild und liest dessen GPS-Koordinaten aus den EXIF-Daten aus."""
    try:
        with Image.open(image_path) as image:
            exif = image.getexif()
            if not exif:
                return None
            gps_ifd_raw = exif.get_ifd(ExifTags.IFD.GPSInfo)
            if not gps_ifd_raw:
                return None
            gps_data = {ExifTags.GPSTAGS.get(tag, tag): value for tag, value in gps_ifd_raw.items()}
            return _parse_gps_ifd(gps_data)
    except (UnidentifiedImageError, OSError, ValueError, KeyError) as exc:
        logger.debug("Konnte EXIF-Daten von '%s' nicht lesen: %s", image_path.name, exc)
        return None


def extract_coordinates(image_path: Path) -> Tuple[Optional[Tuple[float, float]], str]:
    """Ermittelt Koordinaten für ein Bild: zuerst Google-Takeout-Begleitdatei, dann EXIF-Fallback."""
    takeout_coords = extract_coordinates_from_takeout(image_path)
    if takeout_coords is not None:
        return takeout_coords, "takeout"

    exif_coords = extract_gps_coordinates_from_exif(image_path)
    if exif_coords is not None:
        return exif_coords, "exif"

    return None, "keine"


def import_photos(
    source_dir: Path,
    reverse_geocode_enabled: bool = False,
    license_label: str = "eigene Aufnahme",
    dry_run: bool = False,
    recursive: bool = False,
) -> None:
    if not source_dir.is_dir():
        raise NotADirectoryError(f"Quellverzeichnis nicht gefunden: {source_dir}")

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    existing_entries = load_existing_entries()
    logger.info("%d bestehende Einträge in locations.json gefunden.", len(existing_entries))

    pattern_glob = source_dir.rglob("*") if recursive else source_dir.glob("*")
    candidate_files = sorted(p for p in pattern_glob if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS)

    if not candidate_files:
        logger.warning("Keine unterstützten Bilddateien (%s) in '%s' gefunden.", SUPPORTED_EXTENSIONS, source_dir)
        return

    logger.info("%d Bilddatei(en) gefunden. Prüfe GPS-/Takeout-Metadaten ...", len(candidate_files))

    imported_count = 0
    skipped_no_gps: List[str] = []
    skipped_duplicate: List[str] = []
    source_counts = {"takeout": 0, "exif": 0}
    new_entries: List[dict] = list(existing_entries)

    for image_path in candidate_files:
        coordinates, coord_source = extract_coordinates(image_path)
        if coordinates is None:
            skipped_no_gps.append(str(image_path.relative_to(source_dir)))
            continue

        latitude, longitude = coordinates
        source_counts[coord_source] = source_counts.get(coord_source, 0) + 1
        target_filename = build_unique_filename(image_path.name, image_path.suffix)

        entry = {
            "filename": target_filename,
            "storage_path": target_filename,
            "latitude": latitude,
            "longitude": longitude,
            "location_name": None,
            "city": None,
            "country": None,
            "source": license_label,
            "license": license_label,
            "original_filename": image_path.name,
        }

        if reverse_geocode_enabled:
            geo_info = reverse_geocode(latitude, longitude)
            entry.update({k: v for k, v in geo_info.items() if v})
            time.sleep(NOMINATIM_MIN_DELAY_SECONDS)

        new_entries, was_duplicate = merge_entry(new_entries, entry)
        if was_duplicate:
            skipped_duplicate.append(image_path.name)
            continue

        if not dry_run:
            shutil.copy2(image_path, IMAGES_DIR / target_filename)

        imported_count += 1
        logger.info(
            "[%s] %s (Quelle: %s) -> %s (%.5f, %.5f)%s",
            "DRY-RUN" if dry_run else "OK",
            image_path.name,
            coord_source,
            target_filename,
            latitude,
            longitude,
            f", Ort: {entry.get('location_name')}" if entry.get("location_name") else "",
        )

    if not dry_run and imported_count > 0:
        save_entries(new_entries)

    print(f"\n{'=' * 60}")
    print(f"{'VORSCHAU (dry-run, keine Änderungen gespeichert)' if dry_run else 'Import abgeschlossen'}")
    print(f"{'=' * 60}")
    print(f"Importiert:               {imported_count}")
    print(f"  davon aus Takeout-JSON: {source_counts['takeout']}")
    print(f"  davon aus Bild-EXIF:     {source_counts['exif']}")
    print(f"Übersprungen (kein GPS):  {len(skipped_no_gps)}")
    print(f"Übersprungen (Duplikat):  {len(skipped_duplicate)}")
    if skipped_no_gps:
        print("\nOhne GPS-Daten übersprungen (ggf. über Messenger verschickt/EXIF entfernt):")
        for name in skipped_no_gps[:20]:
            print(f"  - {name}")
        if len(skipped_no_gps) > 20:
            print(f"  ... und {len(skipped_no_gps) - 20} weitere")
    if not dry_run and imported_count > 0:
        print(f"\nlocations.json aktualisiert: {METADATA_PATH}")
        if not reverse_geocode_enabled:
            print(
                "Hinweis: location_name/city/country sind noch leer (None). "
                "Öffne locations.json und ergänze sinnvolle Ortsnamen, oder "
                "führe das Skript erneut mit --reverse-geocode aus."
            )
        print("\nNächster Schritt: python -m scripts.seed_database")


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Importiert eigene Fotos (EXIF-GPS oder Google-Takeout-JSON) automatisiert in den GeoTrace-Datensatz."
    )
    parser.add_argument("--source-dir", type=str, required=True, help="Ordner mit den zu importierenden Fotos.")
    parser.add_argument(
        "--reverse-geocode",
        action="store_true",
        help="Ortsname/Stadt/Land automatisch über OpenStreetMap Nominatim ermitteln (benötigt Internet, langsamer).",
    )
    parser.add_argument(
        "--license",
        type=str,
        default="eigene Aufnahme",
        help="Wert für die Felder 'source'/'license' aller importierten Bilder.",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Auch Unterordner durchsuchen (z.B. bei Google-Takeout-Exporten mit Album-/Jahres-Unterordnern nötig).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Nur anzeigen, was importiert würde - keine Dateien kopieren, locations.json nicht verändern.",
    )
    return parser


if __name__ == "__main__":
    configure_logging("INFO")
    args = _build_arg_parser().parse_args()
    import_photos(
        source_dir=Path(args.source_dir),
        reverse_geocode_enabled=args.reverse_geocode,
        license_label=args.license,
        dry_run=args.dry_run,
        recursive=args.recursive,
    )
