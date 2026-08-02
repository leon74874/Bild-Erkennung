"""
Erzeugt einen kleinen, synthetischen Demo-Bilddatensatz für GeoTrace.

=============================================================================
WICHTIGER HINWEIS ZU DIESEM SKRIPT (siehe auch docs/Training.md):
=============================================================================
Dieses Skript lädt KEINE echten Fotos aus dem Internet herunter. Gründe:

  1. Urheberrecht/Lizenzen: Echte Fotos bekannter Orte unterliegen in der
     Regel dem Urheberrecht der Fotografen/Plattformen. Ein automatisches
     Herunterladen und Weiterverbreiten ohne Prüfung der Lizenzbedingungen
     wäre nicht zulässig.
  2. Netzwerkbeschränkungen der Entwicklungsumgebung: Bild-/Foto-Plattformen
     (Mapillary, Flickr, Wikimedia Commons etc.) sind aus der isolierten
     Build-Umgebung heraus nicht erreichbar.

Stattdessen werden hier rein prozedural (mittels PIL/Pillow) generierte,
ABSTRAKTE Platzhalterbilder erzeugt - unterschiedliche Farbverläufe und
geometrische Formen pro Standort, deterministisch aus dem Ortsnamen
abgeleitet. Sie sehen den echten Orten NICHT ähnlich, sind aber
untereinander visuell klar unterscheidbar.

ZWECK: Diese Platzhalterbilder demonstrieren und testen ausschließlich die
TECHNISCHE PIPELINE (Upload -> Embedding -> Vektorsuche -> Schätzung)
Ende-zu-Ende. Sie erlauben KEINE sinnvolle reale Geolokalisierung.

FÜR ECHTE FUNKTIONALITÄT: Die Datenbank muss mit echten, georeferenzierten
Fotos befüllt werden. Eine Schritt-für-Schritt-Anleitung dazu (inkl.
lizenzkonformer Quellen wie Mapillary, Wikimedia Commons oder eigener
Fotosammlungen) befindet sich in docs/Installation.md, Abschnitt
"Eigenen Datensatz aufbauen", sowie in docs/Training.md.

Aufruf:
    python scripts/generate_demo_dataset.py
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "images"
METADATA_PATH = Path(__file__).resolve().parent.parent / "data" / "locations.json"

IMAGE_SIZE = (512, 512)

# Öffentlich bekannte Koordinaten bekannter Orte. Koordinaten sind reine
# geografische Fakten und unterliegen keinem Urheberrecht.
DEMO_LOCATIONS: List[Dict] = [
    {"name": "Eiffelturm", "city": "Paris", "country": "Frankreich", "lat": 48.8584, "lon": 2.2945},
    {"name": "Brandenburger Tor", "city": "Berlin", "country": "Deutschland", "lat": 52.5163, "lon": 13.3777},
    {"name": "Kolosseum", "city": "Rom", "country": "Italien", "lat": 41.8902, "lon": 12.4922},
    {"name": "Freiheitsstatue", "city": "New York", "country": "USA", "lat": 40.6892, "lon": -74.0445},
    {"name": "Big Ben", "city": "London", "country": "Vereinigtes Königreich", "lat": 51.5007, "lon": -0.1246},
    {"name": "Golden Gate Bridge", "city": "San Francisco", "country": "USA", "lat": 37.8199, "lon": -122.4783},
    {"name": "Sydney Opera House", "city": "Sydney", "country": "Australien", "lat": -33.8568, "lon": 151.2153},
    {"name": "Christusstatue", "city": "Rio de Janeiro", "country": "Brasilien", "lat": -22.9519, "lon": -43.2105},
    {"name": "Marienplatz", "city": "München", "country": "Deutschland", "lat": 48.1374, "lon": 11.5755},
    {"name": "Schloss Neuschwanstein", "city": "Schwangau", "country": "Deutschland", "lat": 47.5576, "lon": 10.7498},
    {"name": "Roter Platz", "city": "Moskau", "country": "Russland", "lat": 55.7539, "lon": 37.6208},
    {"name": "Burj Khalifa", "city": "Dubai", "country": "Vereinigte Arabische Emirate", "lat": 25.1972, "lon": 55.2744},
]


def _deterministic_color(seed: int) -> Tuple[int, int, int]:
    """Erzeugt eine deterministische, aus dem Seed abgeleitete RGB-Farbe."""
    rng = random.Random(seed)
    return (rng.randint(30, 220), rng.randint(30, 220), rng.randint(30, 220))


def _generate_synthetic_image(location: Dict) -> Image.Image:
    """Erzeugt ein prozedurales Platzhalterbild für einen Demo-Standort.

    Das Bild besteht aus einem vertikalen Farbverlauf (deterministisch aus
    dem Ortsnamen abgeleitet) sowie einigen zufälligen, aber
    reproduzierbaren geometrischen Formen zur visuellen Unterscheidbarkeit.
    Dient AUSSCHLIESSLICH als technischer Platzhalter (siehe Modul-Docstring).
    """
    name_seed = abs(hash(location["name"])) % (2**32)
    rng = random.Random(name_seed)

    base_color = _deterministic_color(name_seed)
    accent_color = _deterministic_color(name_seed + 99_991)

    img = Image.new("RGB", IMAGE_SIZE, color=base_color)
    draw = ImageDraw.Draw(img)

    # Einfacher vertikaler Farbverlauf zwischen base_color und accent_color
    for y in range(IMAGE_SIZE[1]):
        blend = y / IMAGE_SIZE[1]
        r = int(base_color[0] * (1 - blend) + accent_color[0] * blend)
        g = int(base_color[1] * (1 - blend) + accent_color[1] * blend)
        b = int(base_color[2] * (1 - blend) + accent_color[2] * blend)
        draw.line([(0, y), (IMAGE_SIZE[0], y)], fill=(r, g, b))

    # Ein paar deterministische geometrische Formen
    for _ in range(6):
        shape_type = rng.choice(["ellipse", "rectangle", "line"])
        x0, y0 = rng.randint(0, IMAGE_SIZE[0]), rng.randint(0, IMAGE_SIZE[1])
        x1, y1 = rng.randint(0, IMAGE_SIZE[0]), rng.randint(0, IMAGE_SIZE[1])
        color = _deterministic_color(rng.randint(0, 1_000_000))

        if shape_type == "ellipse":
            draw.ellipse([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], outline=color, width=4)
        elif shape_type == "rectangle":
            draw.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], outline=color, width=4)
        else:
            draw.line([(x0, y0), (x1, y1)], fill=color, width=4)

    # Textlabel am unteren Bildrand
    label = f"{location['name']} ({location['city']}) - SYNTHETISCH"
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None
    draw.rectangle([0, IMAGE_SIZE[1] - 36, IMAGE_SIZE[0], IMAGE_SIZE[1]], fill=(0, 0, 0))
    draw.text((8, IMAGE_SIZE[1] - 26), label, fill=(255, 255, 255), font=font)

    return img


def generate_demo_dataset() -> None:
    """Generiert alle Demo-Bilder und die zugehörige locations.json-Metadatendatei."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    entries = []

    for index, location in enumerate(DEMO_LOCATIONS):
        image = _generate_synthetic_image(location)
        filename = f"demo_{index:03d}_{location['city'].lower().replace(' ', '_')}.jpg"
        filepath = OUTPUT_DIR / filename
        image.save(filepath, "JPEG", quality=90)

        entries.append(
            {
                "filename": filename,
                "storage_path": filename,
                "latitude": location["lat"],
                "longitude": location["lon"],
                "location_name": location["name"],
                "city": location["city"],
                "country": location["country"],
                "source": "synthetic-demo-generator",
                "license": "Von GeoTrace generiert (technischer Platzhalter, keine reale Aufnahme)",
            }
        )
        print(f"[OK] Demo-Bild erzeugt: {filename}")

    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)

    print(f"\n{len(entries)} Demo-Bilder erzeugt in: {OUTPUT_DIR}")
    print(f"Metadaten gespeichert in: {METADATA_PATH}")
    print(
        "\nHINWEIS: Dies sind SYNTHETISCHE Platzhalterbilder zum Testen der Pipeline, "
        "keine echten Fotos. Siehe docs/Installation.md für den Aufbau eines "
        "echten, lizenzkonformen Datensatzes."
    )


if __name__ == "__main__":
    generate_demo_dataset()
