"""
Gemeinsame Pytest-Fixtures für alle Backend-Tests.

Design-Entscheidung: Die Tests verwenden bewusst NICHT die echten
ML-Abhängigkeiten (PyTorch/Transformers/FAISS), sondern Test-Doubles:

  - Eine In-Memory-SQLite-Datenbank statt PostgreSQL/PostGIS
  - Einen NumpyVectorIndexService statt FAISS (funktional identisch,
    aber ohne native Abhängigkeit)
  - Einen FakeEmbeddingService, der deterministische, aber vom
    Bildinhalt abhängige Vektoren erzeugt, statt eines echten neuronalen
    Netzes

Dadurch sind die Tests schnell (Millisekunden statt Sekunden pro Test),
benötigen keine GPU/kein großes Modell-Downloads und laufen zuverlässig
in jeder CI-Umgebung. Die eigentliche ML-Logik (Modell laden, Inferenz)
wird stattdessen durch sorgfältiges Code-Review und manuelle Tests mit
echten Abhängigkeiten abgesichert (siehe docs/Troubleshooting.md).
"""
import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api import deps
from app.db import crud
from app.db.database import Base
from app.main import app
from app.services.vector_index_service import NumpyVectorIndexService

TEST_EMBEDDING_DIM = 8


class FakeEmbeddingService:
    """Test-Double für EmbeddingService.

    Erzeugt deterministische Vektoren basierend auf der durchschnittlichen
    Pixelfarbe eines herunterskalierten Bildes. Dadurch führen visuell
    ähnliche Testbilder (z.B. gleiche Farbe) zu ähnlichen Vektoren, ohne
    dass PyTorch/Transformers installiert sein müssen.
    """

    def generate_embedding(self, image: Image.Image) -> np.ndarray:
        small = image.convert("RGB").resize((4, 2))
        pixels = np.asarray(small, dtype="float32").flatten()

        if len(pixels) >= TEST_EMBEDDING_DIM:
            vector = pixels[:TEST_EMBEDDING_DIM]
        else:
            vector = np.pad(pixels, (0, TEST_EMBEDDING_DIM - len(pixels)))

        norm = np.linalg.norm(vector)
        return vector / norm if norm > 0 else vector


def make_test_image_bytes(color=(255, 0, 0), size=(16, 16)) -> bytes:
    """Erzeugt die Rohbytes eines einfarbigen Testbildes im JPEG-Format."""
    img = Image.new("RGB", size, color=color)
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG")
    return buffer.getvalue()


@pytest.fixture()
def db_session():
    """Erstellt für jeden Test eine frische, isolierte In-Memory-SQLite-DB."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    testing_session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def populated_vector_index(db_session, tmp_path):
    """Erstellt einen kleinen, deterministischen Testdatensatz (3 Testbilder)
    sowohl in der Test-DB als auch im (NumPy-basierten) Vektorindex."""
    fake_embedder = FakeEmbeddingService()
    index = NumpyVectorIndexService(dimension=TEST_EMBEDDING_DIM, index_path=str(tmp_path / "test.index"))

    test_locations = [
        {"color": (255, 0, 0), "name": "Rotes Testgebäude", "city": "Teststadt A", "lat": 48.1, "lon": 11.5},
        {"color": (0, 255, 0), "name": "Grünes Testgebäude", "city": "Teststadt B", "lat": 52.5, "lon": 13.4},
        {"color": (0, 0, 255), "name": "Blaues Testgebäude", "city": "Teststadt C", "lat": 40.7, "lon": -74.0},
    ]

    for i, loc in enumerate(test_locations):
        img = Image.new("RGB", (16, 16), color=loc["color"])
        embedding = fake_embedder.generate_embedding(img)
        index.add(embedding, item_id=i)
        crud.create_geo_image(
            db_session,
            faiss_id=i,
            filename=f"test_{i}.jpg",
            storage_path=f"test_{i}.jpg",
            latitude=loc["lat"],
            longitude=loc["lon"],
            location_name=loc["name"],
            city=loc["city"],
            country="Testland",
            source="unit-test",
            license="test",
        )

    return index, test_locations


@pytest.fixture()
def client(db_session, populated_vector_index):
    """FastAPI TestClient mit überschriebenen Dependencies (DB, Embedding,
    Vektorindex), sodass keine echte Datenbank oder ML-Infrastruktur
    benötigt wird."""
    index, _ = populated_vector_index

    def override_get_db():
        yield db_session

    app.dependency_overrides[deps.get_db] = override_get_db
    app.dependency_overrides[deps.get_embedding_service] = lambda: FakeEmbeddingService()
    app.dependency_overrides[deps.get_vector_index_service] = lambda: index

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
