"""
Validierung und sichere Vorverarbeitung von hochgeladenen Bildern.

Dieses Modul implementiert mehrere Sicherheitsebenen für Datei-Uploads:
  1. Prüfung der Content-Type-Angabe gegen eine Allowlist
  2. Prüfung der Dateigröße gegen ein konfigurierbares Limit
  3. Tatsächliche Verifikation, dass es sich um ein valides, dekodierbares
     Bild handelt (verhindert als Bild getarnte, aber tatsächlich andere
     Dateien - z.B. ausführbarer Code mit falscher Endung)
  4. Begrenzung der maximalen Bildabmessungen (Schutz vor "Decompression
     Bomb"-artigen, übermäßig großen Bildern, die den Server durch
     exzessiven Speicherverbrauch lahmlegen könnten)
  5. Erzeugung kollisionssicherer, pfad-traversal-sicherer Dateinamen
     (niemals der vom Client übermittelte Originalname wird direkt als
     Speicherpfad verwendet)
"""
import io
import logging
import uuid

from PIL import Image, UnidentifiedImageError

from app.core.config import get_settings
from app.core.exceptions import InvalidImageError

logger = logging.getLogger(__name__)

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
MAX_DIMENSION_PX = 4096


def validate_and_open_image(raw_bytes: bytes, filename: str, content_type: str) -> Image.Image:
    """Validiert Roh-Bytes eines Uploads und gibt ein sicher geöffnetes PIL-Image zurück.

    Args:
        raw_bytes: Der rohe Dateiinhalt.
        filename: Der vom Client übermittelte Dateiname (nur zu Logging-/
            Endungs-Zwecken, wird NICHT als Speicherpfad verwendet).
        content_type: Der vom Client übermittelte MIME-Type.

    Returns:
        Ein geöffnetes, auf RGB konvertiertes PIL-Image-Objekt.

    Raises:
        InvalidImageError: Wenn eine der Validierungen fehlschlägt.
    """
    settings = get_settings()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024

    if not raw_bytes:
        raise InvalidImageError("Die hochgeladene Datei ist leer.")

    if len(raw_bytes) > max_bytes:
        raise InvalidImageError(
            f"Die Datei ist zu groß ({len(raw_bytes) / (1024 * 1024):.1f} MB). "
            f"Maximal erlaubt sind {settings.max_upload_size_mb} MB."
        )

    if content_type not in ALLOWED_CONTENT_TYPES:
        raise InvalidImageError(
            f"Dateityp '{content_type}' wird nicht unterstützt. "
            f"Erlaubt sind: {', '.join(sorted(ALLOWED_CONTENT_TYPES))}."
        )

    # Schritt 1: Grundlegende Integritätsprüfung. Image.verify() liest die
    # Datei und prüft ihre Struktur, macht das Objekt danach aber
    # unbrauchbar - daher muss das Bild anschließend erneut geöffnet werden.
    try:
        verification_image = Image.open(io.BytesIO(raw_bytes))
        verification_image.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise InvalidImageError("Die Datei konnte nicht als gültiges Bild erkannt werden.") from exc

    # Schritt 2: Tatsächliches Laden und Normalisieren auf RGB.
    try:
        image = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise InvalidImageError("Das Bild konnte nicht geladen werden.") from exc

    width, height = image.size
    if width == 0 or height == 0:
        raise InvalidImageError("Das Bild hat ungültige Abmessungen (Breite oder Höhe ist 0).")

    if max(width, height) > MAX_DIMENSION_PX:
        scale = MAX_DIMENSION_PX / max(width, height)
        new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
        logger.info("Bild '%s' wird von %sx%s auf %s skaliert.", filename, width, height, new_size)
        image = image.resize(new_size, Image.LANCZOS)

    return image


def generate_safe_filename(original_filename: str) -> str:
    """Erzeugt einen kollisionssicheren, pfad-traversal-sicheren Dateinamen.

    Der zurückgegebene Name basiert ausschließlich auf einer zufälligen
    UUID und einer (validierten) Dateiendung - der ursprüngliche Dateiname
    des Clients fließt NICHT in den Speicherpfad ein, um Path-Traversal-
    Angriffe (z.B. "../../etc/passwd") und Namenskollisionen auszuschließen.
    """
    suffix = "jpg"
    if original_filename and "." in original_filename:
        candidate_suffix = original_filename.rsplit(".", 1)[-1].lower()
        if candidate_suffix in ALLOWED_EXTENSIONS:
            suffix = candidate_suffix
    return f"{uuid.uuid4().hex}.{suffix}"
