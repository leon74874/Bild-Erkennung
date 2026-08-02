"""
Zentrale Logging-Konfiguration.

Best Practice: Anstatt in jedem Modul eigene print()-Aufrufe oder
individuell konfigurierte Logger zu verwenden, wird das Root-Logging hier
EINMALIG beim Anwendungsstart konfiguriert. Alle Module verwenden
anschließend `logging.getLogger(__name__)` und erben automatisch diese
Konfiguration (Konsole + rotierende Datei unter ./logs/geotrace.log).
"""
import logging
import logging.handlers
import os


def configure_logging(log_level: str = "INFO") -> None:
    """Konfiguriert Konsolen- und Datei-Logging für die gesamte Anwendung.

    Args:
        log_level: Gewünschtes Log-Level als String (z.B. "DEBUG", "INFO",
            "WARNING", "ERROR").
    """
    os.makedirs("logs", exist_ok=True)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level.upper())

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Verhindert doppelte Handler bei mehrfachem Import/Reload (z.B. durch
    # uvicorn --reload oder wiederholte Testläufe).
    if root_logger.handlers:
        return

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    try:
        file_handler = logging.handlers.RotatingFileHandler(
            filename=os.path.join("logs", "geotrace.log"),
            maxBytes=5 * 1024 * 1024,  # 5 MB pro Datei
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)
    except OSError:
        # Falls das Dateisystem keine Schreibrechte erlaubt (z.B. in
        # manchen CI-Umgebungen), läuft die Anwendung trotzdem mit
        # Konsolen-Logging weiter, anstatt komplett abzustürzen.
        root_logger.warning("Konnte keine Logdatei anlegen - es wird nur auf die Konsole geloggt.")

    # Reduziert das Rauschen sehr gesprächiger Drittbibliotheken.
    logging.getLogger("uvicorn.access").setLevel("WARNING")
    logging.getLogger("multipart").setLevel("WARNING")
