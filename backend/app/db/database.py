"""
Datenbank-Verbindungsmanagement (SQLAlchemy).

Stellt Engine, Session-Factory und die Declarative Base bereit, von der
alle ORM-Modelle erben. Für FastAPI-Requests wird die Session über die
Dependency `get_db()` (siehe app/api/deps.py) pro Request geöffnet und
wieder geschlossen. Für Skripte außerhalb von FastAPI (Seeding,
Index-Aufbau) steht der Context-Manager `session_scope()` zur Verfügung.
"""
import logging
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# SQLite benötigt für die Verwendung across mehrerer Threads (z.B. in
# Tests mit TestClient) das check_same_thread=False-Flag. PostgreSQL
# benötigt dieses Flag nicht.
connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

# pool_pre_ping=True: prüft Verbindungen vor Verwendung und verbindet bei
# Bedarf neu - wichtig, da Docker-Container/DB gelegentlich neu starten.
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Basisklasse für alle ORM-Modelle."""


@contextmanager
def session_scope() -> Iterator[Session]:
    """Context-Manager für Datenbank-Sessions außerhalb von FastAPI-Requests
    (z.B. in den Skripten unter backend/scripts/).

    Committet automatisch bei Erfolg und rollt bei Fehlern zurück.
    """
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("Datenbank-Transaktion wurde zurückgerollt.")
        raise
    finally:
        session.close()
