"""
Erzeugung visueller Bild-Embeddings mittels DINOv2.

DINOv2 (Meta AI) ist ein selbstüberwacht (self-supervised) trainiertes
Vision-Transformer-Modell, das für ein Bild einen hochdimensionalen
Vektor (Embedding) erzeugt, der dessen visuellen Inhalt repräsentiert.
Visuell ähnliche Bilder (z.B. dieselbe Sehenswürdigkeit aus leicht
unterschiedlichen Blickwinkeln) erzeugen dabei Embeddings, die im
Vektorraum nah beieinander liegen - genau diese Eigenschaft macht DINOv2
zur Grundlage der Ähnlichkeitssuche in GeoTrace.

Design-Entscheidung "Lazy Loading":
Das Modell wird NICHT beim Import dieses Moduls geladen, sondern erst
beim ersten tatsächlichen Aufruf von generate_embedding(). Das hat zwei
wichtige Vorteile:

  1. Schneller Serverstart: FastAPI kann sofort starten und z.B. den
     /health-Endpunkt bedienen, auch während das (mehrere hundert MB
     große) Modell im Hintergrund noch heruntergeladen/geladen wird.
  2. Entkopplung: Module, die embedding_service.py importieren, benötigen
     PyTorch/Transformers nicht zwingend bereits beim Import - das
     erleichtert z.B. Unit-Tests, die diesen Service durch ein
     Test-Double ersetzen (siehe backend/tests/conftest.py).
"""
import logging
from typing import Optional

import numpy as np
from PIL import Image

from app.core.config import Settings
from app.core.exceptions import EmbeddingGenerationError

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Kapselt das Laden und die Inferenz des DINOv2-Embedding-Modells."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._model = None
        self._processor = None
        self._device: Optional[str] = None

    @property
    def is_loaded(self) -> bool:
        """Gibt an, ob das Modell bereits (verzögert) geladen wurde."""
        return self._model is not None

    def _load_model(self) -> None:
        """Lädt Modell und Prozessor, falls noch nicht geschehen (idempotent)."""
        if self._model is not None:
            return

        try:
            import torch
            from transformers import AutoImageProcessor, AutoModel
        except ImportError as exc:
            raise EmbeddingGenerationError(
                "PyTorch und/oder Transformers sind nicht installiert. Bitte im "
                "backend/-Verzeichnis 'pip install -r requirements.txt' ausführen."
            ) from exc

        device = "cpu"
        if self._settings.embedding_device == "cuda" and torch.cuda.is_available():
            device = "cuda"
        elif self._settings.embedding_device == "cuda" and not torch.cuda.is_available():
            logger.warning(
                "EMBEDDING_DEVICE=cuda konfiguriert, aber keine CUDA-fähige GPU gefunden. "
                "Falle auf CPU zurück."
            )

        logger.info(
            "Lade Embedding-Modell '%s' auf Gerät '%s' ... (beim ersten Start wird das "
            "Modell ggf. aus dem Internet heruntergeladen, das kann einige Minuten dauern)",
            self._settings.embedding_model_name,
            device,
        )

        try:
            processor = AutoImageProcessor.from_pretrained(self._settings.embedding_model_name)
            model = AutoModel.from_pretrained(self._settings.embedding_model_name)
            model.to(device)
            model.eval()
        except Exception as exc:  # Netzwerk-, Speicher- oder Modellfehler
            raise EmbeddingGenerationError(
                f"Modell '{self._settings.embedding_model_name}' konnte nicht geladen "
                f"werden: {exc}"
            ) from exc

        self._model = model
        self._processor = processor
        self._device = device
        logger.info("Embedding-Modell erfolgreich geladen (Gerät: %s).", device)

    def generate_embedding(self, image: Image.Image) -> np.ndarray:
        """Erzeugt ein L2-normalisiertes Embedding für das übergebene Bild.

        Args:
            image: Ein PIL-Image (wird intern nach RGB konvertiert).

        Returns:
            NumPy-Array der Form (embedding_dimension,), dtype float32,
            mit L2-Norm 1. Durch die Normalisierung entspricht das
            Skalarprodukt zweier Embeddings direkt der Kosinus-Ähnlichkeit,
            was eine effiziente Suche mittels FAISS IndexFlatIP erlaubt.

        Raises:
            EmbeddingGenerationError: Wenn das Modell nicht geladen werden
                kann oder die Inferenz fehlschlägt.
        """
        self._load_model()
        import torch  # An dieser Stelle durch _load_model() garantiert verfügbar

        inputs = self._processor(images=image.convert("RGB"), return_tensors="pt")
        inputs = {key: value.to(self._device) for key, value in inputs.items()}

        try:
            with torch.no_grad():
                outputs = self._model(**inputs)
        except Exception as exc:
            raise EmbeddingGenerationError(f"Fehler bei der Modell-Inferenz: {exc}") from exc

        # DINOv2 liefert im CLS-Token (erste Position der Sequenzausgabe)
        # eine globale, bildweite Repräsentation - ideal für Bildähnlichkeit
        # (im Gegensatz zu den Patch-Tokens, die lokale Bildregionen
        # repräsentieren und eher für Segmentierung/Detektion geeignet sind).
        cls_token = outputs.last_hidden_state[:, 0, :]
        embedding = cls_token.squeeze(0).detach().cpu().numpy().astype("float32")

        norm = np.linalg.norm(embedding)
        if norm > 0:
            embedding = embedding / norm
        return embedding
