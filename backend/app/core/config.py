"""
Zentrale Konfiguration der GeoTrace-Anwendung.

Alle Einstellungen werden über Umgebungsvariablen (bzw. eine .env-Datei)
gesteuert. Das ermöglicht unterschiedliche Konfigurationen für lokale
Entwicklung, Tests und den Produktivbetrieb (Docker Compose), ohne den
Code ändern zu müssen (12-Factor-App-Prinzip).
"""
from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Enthält alle konfigurierbaren Parameter der Anwendung."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Allgemein ---
    app_name: str = "GeoTrace API"
    environment: str = "development"
    log_level: str = "INFO"

    # --- Datenbank ---
    database_url: str = Field(
        default="postgresql+psycopg2://geotrace:geotrace@localhost:5432/geotrace",
        description="SQLAlchemy-Connection-String zur PostgreSQL/PostGIS-Datenbank.",
    )

    # --- Embedding-Modell (Computer Vision) ---
    embedding_model_name: str = Field(
        default="facebook/dinov2-base",
        description="HuggingFace-Modell-ID des Vision-Transformer-Modells für Bild-Embeddings.",
    )
    embedding_device: str = Field(
        default="cpu",
        description="Zielgerät für Modell-Inferenz: 'cpu' oder 'cuda'.",
    )
    embedding_dimension: int = Field(
        default=768,
        description="Dimension der erzeugten Embedding-Vektoren (768 für dinov2-base).",
    )

    # --- Vektorsuche ---
    faiss_index_path: str = Field(
        default="./data/faiss_index/geotrace.index",
        description="Pfad zur persistierten Indexdatei.",
    )
    vector_backend: str = Field(
        default="auto",
        description="'auto' (FAISS mit NumPy-Fallback), 'faiss' oder 'numpy'.",
    )
    top_k_results: int = Field(default=5, description="Standardanzahl der zurückgegebenen Treffer.")

    # --- Datei-Uploads ---
    max_upload_size_mb: int = Field(default=15, description="Maximale Upload-Größe in Megabyte.")
    media_root: str = Field(
        default="./data/images",
        description="Verzeichnis, in dem Referenzbilder gespeichert und über /media ausgeliefert werden.",
    )

    # --- API / Sicherheit ---
    cors_origins: List[str] = Field(
        default_factory=lambda: ["http://localhost:5173"],
        description="Erlaubte Frontend-Origins für CORS.",
    )
    rate_limit_locate: str = Field(
        default="10/minute",
        description="Rate-Limit für den /api/v1/locate-Endpunkt (slowapi-Syntax).",
    )


@lru_cache
def get_settings() -> Settings:
    """
    Gibt eine (gecachte) Instanz der Settings zurück.

    lru_cache sorgt dafür, dass die .env-Datei nur einmal pro Prozess
    eingelesen wird und alle Teile der Anwendung dieselbe Konfiguration
    verwenden.
    """
    return Settings()
