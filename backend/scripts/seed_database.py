"""
Befüllt die PostgreSQL-Datenbank und den Vektorindex mit dem generierten
Demo-Datensatz (siehe scripts/generate_demo_dataset.py).

Voraussetzungen:
  - Die Datei data/locations.json und die zugehörigen Bilder in
    data/images/ müssen existieren:
        python scripts/generate_demo_dataset.py
  - Die Datenbank muss erreichbar sein (DATABASE_URL in .env korrekt
    gesetzt bzw. `docker compose up -d db` bereits ausgeführt).
  - PyTorch und Transformers müssen installiert sein, da für jedes Bild
    ein echtes DINOv2-Embedding berechnet wird (siehe requirements.txt).

Aufruf (im backend/-Verzeichnis):
    python -m scripts.seed_database
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from PIL import Image

from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.db import crud
from app.db.database import Base, engine, session_scope
from app.services.embedding_service import EmbeddingService
from app.services.vector_index_service import create_vector_index_service

logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
METADATA_PATH = DATA_DIR / "locations.json"
IMAGES_DIR = DATA_DIR / "images"


def seed_database() -> None:
    """Erstellt Tabellen (falls nötig), berechnet Embeddings und befüllt DB + Index."""
    settings = get_settings()
    configure_logging(settings.log_level)

    if not METADATA_PATH.exists():
        raise FileNotFoundError(
            f"Metadaten-Datei nicht gefunden: {METADATA_PATH}. "
            "Bitte zuerst 'python scripts/generate_demo_dataset.py' ausführen."
        )

    logger.info("Erstelle Datenbanktabellen (falls noch nicht vorhanden) ...")
    Base.metadata.create_all(bind=engine)

    with open(METADATA_PATH, "r", encoding="utf-8") as f:
        entries = json.load(f)

    embedding_service = EmbeddingService(settings=settings)
    vector_index = create_vector_index_service(settings)

    inserted_count = 0

    with session_scope() as db:
        next_faiss_id = crud.count_images(db)

        for entry in entries:
            image_path = IMAGES_DIR / entry["storage_path"]
            if not image_path.exists():
                logger.warning("Bilddatei fehlt, überspringe: %s", image_path)
                continue

            image = Image.open(image_path).convert("RGB")
            embedding = embedding_service.generate_embedding(image)

            faiss_id = next_faiss_id
            next_faiss_id += 1

            vector_index.add(embedding, faiss_id)

            crud.create_geo_image(
                db,
                faiss_id=faiss_id,
                filename=entry["filename"],
                storage_path=entry["storage_path"],
                latitude=entry["latitude"],
                longitude=entry["longitude"],
                location_name=entry.get("location_name"),
                city=entry.get("city"),
                country=entry.get("country"),
                source=entry.get("source"),
                license=entry.get("license"),
            )
            inserted_count += 1
            logger.info("Eingefügt: %s (faiss_id=%d)", entry["filename"], faiss_id)

    vector_index.save()
    logger.info(
        "Seeding abgeschlossen. %d Bilder eingefügt. Vektorindex-Größe: %d",
        inserted_count,
        vector_index.size(),
    )


if __name__ == "__main__":
    seed_database()
