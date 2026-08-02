"""
CRUD-Funktionen (Create/Read) für die GeoImage-Tabelle.

Die Kapselung des Datenbankzugriffs in dedizierten Funktionen (statt
direkter ORM-Queries in den API-Routen) hält die Routen schlank, macht
die Datenzugriffslogik wiederverwendbar und vereinfacht das Testen.
Alle Queries verwenden die SQLAlchemy-ORM-Query-API mit parametrisierten
Filtern - eine Anfälligkeit für SQL-Injection besteht dadurch nicht, da
niemals rohe SQL-Strings mit Benutzereingaben zusammengesetzt werden.
"""
from typing import List, Optional

from sqlalchemy.orm import Session

from app.db.models import GeoImage


def get_image_by_faiss_id(db: Session, faiss_id: int) -> Optional[GeoImage]:
    """Lädt ein GeoImage anhand seiner Vektorindex-ID."""
    return db.query(GeoImage).filter(GeoImage.faiss_id == faiss_id).first()


def get_all_images(db: Session) -> List[GeoImage]:
    """Lädt alle GeoImages, sortiert nach ID (für Index-Neuaufbau etc.)."""
    return db.query(GeoImage).order_by(GeoImage.id).all()


def count_images(db: Session) -> int:
    """Gibt die Gesamtzahl gespeicherter Referenzbilder zurück."""
    return db.query(GeoImage).count()


def create_geo_image(
    db: Session,
    *,
    faiss_id: int,
    filename: str,
    storage_path: str,
    latitude: float,
    longitude: float,
    location_name: Optional[str] = None,
    city: Optional[str] = None,
    country: Optional[str] = None,
    source: Optional[str] = None,
    license: Optional[str] = None,
) -> GeoImage:
    """Legt einen neuen georeferenzierten Bildeintrag an und persistiert ihn."""
    db_image = GeoImage(
        faiss_id=faiss_id,
        filename=filename,
        storage_path=storage_path,
        latitude=latitude,
        longitude=longitude,
        location_name=location_name,
        city=city,
        country=country,
        source=source,
        license=license,
    )
    db.add(db_image)
    db.commit()
    db.refresh(db_image)
    return db_image
