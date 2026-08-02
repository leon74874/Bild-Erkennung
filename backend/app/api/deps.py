"""
FastAPI Dependency-Injection-Funktionen.

Durch die Verwendung von FastAPI's Depends()-Mechanismus statt direkter
Modul-Level-Aufrufe in den Routen werden Services austauschbar - das ist
insbesondere für Unit-/Integrationstests entscheidend: Dort werden
get_embedding_service() und get_vector_index_service() über
app.dependency_overrides durch Test-Doubles ersetzt, ohne dass die
Routen selbst angepasst werden müssen (siehe backend/tests/conftest.py).

Die Services werden als Singletons gehalten (einmal erzeugt, danach
wiederverwendet), da insbesondere das Laden des ML-Modells und der
Aufbau des Vektorindex teuer sind und nicht pro Request wiederholt
werden sollen.
"""
from typing import Generator, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.services.embedding_service import EmbeddingService
from app.services.vector_index_service import VectorIndexService, create_vector_index_service

_embedding_service_singleton: Optional[EmbeddingService] = None
_vector_index_singleton: Optional[VectorIndexService] = None


def get_db() -> Generator[Session, None, None]:
    """Liefert pro Request eine Datenbank-Session und schließt sie danach zuverlässig."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_embedding_service() -> EmbeddingService:
    """Liefert die (Singleton-)Instanz des Embedding-Service.

    Das zugrunde liegende ML-Modell wird davon unabhängig weiterhin erst
    beim ersten tatsächlichen Aufruf von generate_embedding() geladen
    (siehe EmbeddingService._load_model).
    """
    global _embedding_service_singleton
    if _embedding_service_singleton is None:
        _embedding_service_singleton = EmbeddingService(settings=get_settings())
    return _embedding_service_singleton


def get_vector_index_service() -> VectorIndexService:
    """Liefert die (Singleton-)Instanz des Vektorindex-Service."""
    global _vector_index_singleton
    if _vector_index_singleton is None:
        _vector_index_singleton = create_vector_index_service(get_settings())
    return _vector_index_singleton
