"""
Vektorindex-Service für die Ähnlichkeitssuche über Bild-Embeddings.

Dieses Modul implementiert das Strategy-Pattern: Eine abstrakte
Basisklasse (VectorIndexService) definiert die Schnittstelle, während
zwei konkrete Implementierungen existieren:

  - FaissVectorIndexService: nutzt Facebook AI Similarity Search (FAISS)
    für sehr schnelle, auch bei großen Datenmengen (Millionen Vektoren)
    performante Ähnlichkeitssuche.
  - NumpyVectorIndexService: reine NumPy-Brute-Force-Suche als Fallback,
    falls FAISS nicht installiert ist (z.B. auf Plattformen ohne
    vorgefertigte Wheels) oder für kleine Prototyp-Datenmengen, bei denen
    der Performance-Unterschied vernachlässigbar ist.

Die Factory-Funktion create_vector_index_service() wählt automatisch die
passende Implementierung ("auto"-Modus) oder erzwingt eine bestimmte
Implementierung über die Konfiguration VECTOR_BACKEND.
"""
from __future__ import annotations

import logging
import os
from abc import ABC, abstractmethod
from typing import List, Tuple

import numpy as np

from app.core.config import Settings
from app.core.exceptions import VectorIndexError

logger = logging.getLogger(__name__)


class VectorIndexService(ABC):
    """Abstrakte Schnittstelle für die Ähnlichkeitssuche über Bild-Embeddings."""

    @abstractmethod
    def add(self, embedding: np.ndarray, item_id: int) -> None:
        """Fügt ein einzelnes Embedding mit zugehöriger ID hinzu."""

    @abstractmethod
    def add_batch(self, embeddings: np.ndarray, ids: np.ndarray) -> None:
        """Fügt mehrere Embeddings gleichzeitig hinzu (effizienter beim Seeding)."""

    @abstractmethod
    def search(self, embedding: np.ndarray, top_k: int) -> List[Tuple[int, float]]:
        """Sucht die top_k ähnlichsten Einträge zu embedding.

        Returns:
            Liste von (item_id, similarity_score)-Tupeln, absteigend nach
            Ähnlichkeit sortiert.
        """

    @abstractmethod
    def save(self) -> None:
        """Persistiert den Index auf die Festplatte."""

    @abstractmethod
    def size(self) -> int:
        """Gibt die Anzahl der im Index gespeicherten Vektoren zurück."""


class NumpyVectorIndexService(VectorIndexService):
    """Brute-Force-Ähnlichkeitssuche auf Basis von NumPy (Kosinus-Ähnlichkeit).

    Da alle Embeddings bereits L2-normalisiert sind (siehe EmbeddingService),
    entspricht das einfache Matrix-Vektor-Skalarprodukt direkt der
    Kosinus-Ähnlichkeit - es ist also keine gesonderte Normalisierung bei
    der Suche notwendig.
    """

    def __init__(self, dimension: int, index_path: str):
        self.dimension = dimension
        self.index_path = index_path
        self._vectors = np.zeros((0, dimension), dtype="float32")
        self._ids: List[int] = []
        self._load_if_exists()

    def _npy_paths(self) -> Tuple[str, str]:
        base, _ = os.path.splitext(self.index_path)
        return f"{base}.vectors.npy", f"{base}.ids.npy"

    def _load_if_exists(self) -> None:
        vectors_path, ids_path = self._npy_paths()
        if os.path.exists(vectors_path) and os.path.exists(ids_path):
            self._vectors = np.load(vectors_path)
            self._ids = np.load(ids_path).tolist()
            logger.info(
                "NumPy-Vektorindex geladen (%d Einträge) von '%s'.", len(self._ids), vectors_path
            )

    def add(self, embedding: np.ndarray, item_id: int) -> None:
        self.add_batch(embedding.reshape(1, -1), np.array([item_id]))

    def add_batch(self, embeddings: np.ndarray, ids: np.ndarray) -> None:
        if embeddings.shape[1] != self.dimension:
            raise VectorIndexError(
                f"Embedding-Dimension {embeddings.shape[1]} passt nicht zur "
                f"konfigurierten Indexdimension {self.dimension}."
            )
        self._vectors = np.vstack([self._vectors, embeddings.astype("float32")])
        self._ids.extend(int(i) for i in ids)

    def search(self, embedding: np.ndarray, top_k: int) -> List[Tuple[int, float]]:
        if self.size() == 0:
            return []
        query = embedding.astype("float32").reshape(1, -1)
        similarities = (self._vectors @ query.T).flatten()
        effective_k = min(top_k, len(similarities))
        top_indices = np.argsort(-similarities)[:effective_k]
        return [(self._ids[i], float(similarities[i])) for i in top_indices]

    def save(self) -> None:
        vectors_path, ids_path = self._npy_paths()
        os.makedirs(os.path.dirname(vectors_path) or ".", exist_ok=True)
        np.save(vectors_path, self._vectors)
        np.save(ids_path, np.array(self._ids, dtype="int64"))
        logger.info(
            "NumPy-Vektorindex gespeichert (%d Einträge) unter '%s'.", len(self._ids), vectors_path
        )

    def size(self) -> int:
        return len(self._ids)


class FaissVectorIndexService(VectorIndexService):
    """Ähnlichkeitssuche mittels FAISS (IndexFlatIP innerhalb eines IndexIDMap).

    IndexFlatIP: exakte (nicht approximative) Suche über das Skalarprodukt
    (Inner Product) - bei L2-normalisierten Vektoren äquivalent zur
    Kosinus-Ähnlichkeit. Für sehr große Datenmengen (> mehrere Millionen
    Bilder) könnte in einer späteren Phase auf einen approximativen
    Indextyp (z.B. IndexIVFFlat oder HNSW) umgestellt werden, um die
    Suchgeschwindigkeit auf Kosten minimaler Genauigkeit weiter zu erhöhen.
    """

    def __init__(self, dimension: int, index_path: str):
        import faiss  # Lokaler Import: FAISS ist eine optionale Abhängigkeit

        self._faiss = faiss
        self.dimension = dimension
        self.index_path = index_path
        self._index = self._load_or_create()

    def _load_or_create(self):
        if os.path.exists(self.index_path):
            logger.info("Lade bestehenden FAISS-Index von '%s'.", self.index_path)
            return self._faiss.read_index(self.index_path)
        logger.info("Erstelle neuen FAISS-Index (Dimension=%d).", self.dimension)
        flat_index = self._faiss.IndexFlatIP(self.dimension)
        return self._faiss.IndexIDMap(flat_index)

    def add(self, embedding: np.ndarray, item_id: int) -> None:
        self.add_batch(embedding.reshape(1, -1), np.array([item_id]))

    def add_batch(self, embeddings: np.ndarray, ids: np.ndarray) -> None:
        if embeddings.shape[1] != self.dimension:
            raise VectorIndexError(
                f"Embedding-Dimension {embeddings.shape[1]} passt nicht zur "
                f"konfigurierten Indexdimension {self.dimension}."
            )
        self._index.add_with_ids(embeddings.astype("float32"), ids.astype("int64"))

    def search(self, embedding: np.ndarray, top_k: int) -> List[Tuple[int, float]]:
        if self.size() == 0:
            return []
        query = embedding.astype("float32").reshape(1, -1)
        effective_k = min(top_k, self.size())
        similarities, ids = self._index.search(query, effective_k)
        return [
            (int(idx), float(sim))
            for idx, sim in zip(ids[0], similarities[0])
            if idx != -1  # FAISS liefert -1 für "kein Treffer gefunden"
        ]

    def save(self) -> None:
        os.makedirs(os.path.dirname(self.index_path) or ".", exist_ok=True)
        self._faiss.write_index(self._index, self.index_path)
        logger.info("FAISS-Index gespeichert (%d Einträge) unter '%s'.", self.size(), self.index_path)

    def size(self) -> int:
        return int(self._index.ntotal)


def create_vector_index_service(settings: Settings) -> VectorIndexService:
    """Factory-Funktion: wählt automatisch die passende Backend-Implementierung.

    Verhalten abhängig von settings.vector_backend:
      - "numpy": erzwingt die reine NumPy-Implementierung
      - "faiss": erzwingt FAISS (löst ImportError aus, falls nicht installiert)
      - "auto"  (Standard): versucht FAISS zu verwenden, fällt bei
        ImportError automatisch und mit einer Log-Warnung auf die
        NumPy-Implementierung zurück
    """
    backend = settings.vector_backend.lower()

    if backend == "numpy":
        return NumpyVectorIndexService(settings.embedding_dimension, settings.faiss_index_path)

    if backend == "faiss":
        return FaissVectorIndexService(settings.embedding_dimension, settings.faiss_index_path)

    try:
        return FaissVectorIndexService(settings.embedding_dimension, settings.faiss_index_path)
    except ImportError:
        logger.warning(
            "FAISS ist nicht installiert - verwende den NumPy-Fallback für die "
            "Vektorsuche. Für große Datenmengen (> einige zehntausend Bilder) wird "
            "die Installation von 'faiss-cpu' dringend empfohlen (siehe requirements.txt)."
        )
        return NumpyVectorIndexService(settings.embedding_dimension, settings.faiss_index_path)
