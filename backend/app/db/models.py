"""
ORM-Modelle der GeoTrace-Datenbank.

Hinweis zu PostGIS: Die tatsächliche PostgreSQL-Tabelle (siehe db/init.sql)
besitzt zusätzlich eine `geom GEOGRAPHY(POINT, 4326)`-Spalte, die über einen
Trigger automatisch aus latitude/longitude berechnet und per GIST-Index für
räumliche Abfragen (z.B. "alle Bilder im Umkreis von X km") optimiert ist.
Diese Spalte wird hier bewusst NICHT im ORM gemappt, damit dieselben
Modelle sowohl gegen PostgreSQL/PostGIS (Produktivbetrieb) als auch gegen
SQLite (schnelle, isolierte Unit-Tests ohne PostGIS-Abhängigkeit)
funktionieren. Spätere Phasen können GeoAlchemy2 für native ORM-seitige
räumliche Abfragen ergänzen (siehe Architecture.md, Abschnitt
"Verbesserungsvorschläge").
"""
from sqlalchemy import Column, DateTime, Float, Integer, String
from sqlalchemy.sql import func

from app.db.database import Base


class GeoImage(Base):
    """Repräsentiert ein georeferenziertes Referenzbild in der Datenbank.

    Die eigentlichen Bild-Embeddings werden NICHT in dieser Tabelle
    gespeichert, sondern im separaten Vektorindex (FAISS/NumPy). Die
    Spalte `faiss_id` stellt die Verbindung zwischen einem Eintrag im
    Vektorindex und den relationalen Metadaten her.
    """

    __tablename__ = "geo_images"

    id = Column(Integer, primary_key=True, index=True)
    faiss_id = Column(Integer, unique=True, nullable=False, index=True)

    filename = Column(String(255), nullable=False)
    storage_path = Column(String(512), nullable=False)

    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)

    location_name = Column(String(255), nullable=True)
    city = Column(String(255), nullable=True)
    country = Column(String(255), nullable=True)

    source = Column(String(255), nullable=True)
    license = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self) -> str:  # pragma: no cover - nur zu Debug-Zwecken
        return f"<GeoImage id={self.id} faiss_id={self.faiss_id} location={self.location_name!r}>"
