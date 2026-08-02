"""
Baut den Vektorindex (FAISS oder NumPy-Fallback) komplett aus den in der
Datenbank hinterlegten Bildern neu auf.

Nützlich, wenn:
  - die Indexdatei gelöscht oder beschädigt wurde,
  - das Embedding-Modell gewechselt wurde und alle Vektoren neu berechnet
    werden müssen (z.B. Wechsel von dinov2-base auf dinov2-large),
  - der Index auf ein anderes Backend (FAISS <-> NumPy) migriert werden soll.

Das Skript liest dazu die auf der Festplatte gespeicherten Originalbilder
erneut ein (media_root/storage_path) und berechnet die Embeddings neu -
die Rohbilder sind also die "Quelle der Wahrheit", nicht der Vektorindex.

Aufruf (im backend/-Verzeichnis):
    python -m scripts.build_faiss_index
"""
from __future__ import annotations

import logging
import os

from PIL import Image

from app.core.config import get_settings
from app.core.logging_config import configure_logging
from app.db import crud
from app.db.database import session_scope
from app.services.embedding_service import EmbeddingService
from app.services.vector_index_service import create_vector_index_service

logger = logging.getLogger(__name__)


def _remove_existing_index_files(index_path: str) -> None:
    """Entfernt alte Indexdateien (FAISS- oder NumPy-Format), um einen
    garantiert sauberen Neuaufbau zu erzwingen."""
    candidates = [
        index_path,
        os.path.splitext(index_path)[0] + ".vectors.npy",
        os.path.splitext(index_path)[0] + ".ids.npy",
    ]
    for path in candidates:
        if os.path.exists(path):
            os.remove(path)
            logger.info("Alte Indexdatei entfernt: %s", path)


def build_faiss_index() -> None:
    """Berechnet alle Embeddings neu und baut den Vektorindex von Grund auf."""
    settings = get_settings()
    configure_logging(settings.log_level)

    embedding_service = EmbeddingService(settings=settings)
    _remove_existing_index_files(settings.faiss_index_path)
    vector_index = create_vector_index_service(settings)

    processed_count = 0

    with session_scope() as db:
        images = crud.get_all_images(db)
        logger.info("Baue Index für %d Bilder neu auf ...", len(images))

        for db_image in images:
            image_path = os.path.join(settings.media_root, db_image.storage_path)
            if not os.path.exists(image_path):
                logger.warning("Bilddatei fehlt, überspringe: %s", image_path)
                continue

            image = Image.open(image_path).convert("RGB")
            embedding = embedding_service.generate_embedding(image)
            vector_index.add(embedding, db_image.faiss_id)
            processed_count += 1

    vector_index.save()
    logger.info(
        "Indexaufbau abgeschlossen. %d Bilder verarbeitet. Indexgröße: %d",
        processed_count,
        vector_index.size(),
    )


if __name__ == "__main__":
    build_faiss_index()
