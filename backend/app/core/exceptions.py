"""
Anwendungsspezifische Ausnahmen.

Durch eigene Exception-Klassen (statt generischer Exception/ValueError)
können wir in main.py gezielte, saubere HTTP-Fehlerantworten erzeugen und
gleichzeitig in Logs klar erkennen, welche Fehlerkategorie vorliegt.
"""


class GeoTraceError(Exception):
    """Basisklasse für alle anwendungsspezifischen Fehler in GeoTrace."""


class InvalidImageError(GeoTraceError):
    """Wird ausgelöst, wenn ein hochgeladenes Bild ungültig, zu groß oder
    von einem nicht unterstützten Typ ist."""


class EmbeddingGenerationError(GeoTraceError):
    """Wird ausgelöst, wenn das Embedding-Modell nicht geladen werden kann
    oder die Inferenz fehlschlägt (z.B. fehlende ML-Abhängigkeiten)."""


class VectorIndexError(GeoTraceError):
    """Wird ausgelöst bei Problemen mit dem Vektorindex (FAISS oder
    NumPy-Fallback), z.B. bei Dimensions-Mismatches."""
