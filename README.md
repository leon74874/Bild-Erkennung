# GeoTrace

**GeoTrace** ist ein quelloffener Prototyp zur Schätzung des wahrscheinlichen
Aufnahmeortes eines Fotos anhand visueller Ähnlichkeit zu einer Datenbank
georeferenzierter Referenzbilder – konzeptionell inspiriert von kommerziellen
Diensten wie GeoSpy.ai, jedoch vollständig quelloffen und lokal betreibbar.

> **Phase 1 (dieser Stand):** Bild-Upload, Embedding-Erzeugung, Ähnlichkeitssuche
> gegen eine Referenzdatenbank, Anzeige der ähnlichsten Treffer und eine erste,
> regelbasierte Standortschätzung mit nachvollziehbarer Begründung.
>
> **Noch NICHT enthalten** (spätere Phasen): eigenes Modelltraining,
> Satellitenbildabgleich, komplexe probabilistische Modelle, LLM-gestützte
> Erklärungen, Videoanalyse.

---

## Inhaltsverzeichnis

- [Funktionsumfang (Phase 1)](#funktionsumfang-phase-1)
- [Architekturüberblick](#architekturüberblick)
- [Schnellstart](#schnellstart)
- [Projektstruktur](#projektstruktur)
- [Dokumentation](#dokumentation)
- [Wichtiger Hinweis zu den Demo-Daten](#wichtiger-hinweis-zu-den-demo-daten)
- [Sicherheit](#sicherheit)
- [Lizenz](#lizenz)

---

## Funktionsumfang (Phase 1)

- 📤 **Bild-Upload** per Drag & Drop oder Dateiauswahl (JPEG/PNG/WEBP)
- 🧠 **Visuelles Embedding** mittels DINOv2 (Vision Transformer, Meta AI)
- 🔍 **Ähnlichkeitssuche** gegen eine Datenbank georeferenzierter Bilder
  (FAISS, mit automatischem Fallback auf eine reine NumPy-Implementierung)
- 🗺️ **Kartenvisualisierung** der Treffer und der geschätzten Position
  (OpenStreetMap/Leaflet)
- 📍 **Regelbasierte Standortschätzung** mit für Menschen lesbarer Begründung
  (Konfidenzwert, geografischer Streuradius, dominante Region) – **ohne LLM**
- 🛡️ Validierte, sichere Datei-Uploads, Rate-Limiting, strukturiertes Logging
- 🐳 Vollständig containerisiert (Docker Compose: PostgreSQL/PostGIS,
  FastAPI-Backend, React-Frontend)

## Architekturüberblick

```
┌─────────────┐      HTTPS/JSON      ┌──────────────────┐
│   Frontend  │ ───────────────────► │     Backend       │
│ React + TS  │ ◄─────────────────── │  FastAPI (Python) │
│  (nginx)    │                      └─────────┬─────────┘
└─────────────┘                                │
                                    ┌───────────┼────────────┐
                                    │                         │
                          ┌─────────▼─────────┐   ┌──────────▼──────────┐
                          │  Vektorindex        │   │  PostgreSQL/PostGIS │
                          │  FAISS / NumPy       │   │  (Bild-Metadaten,   │
                          │  (DINOv2-Embeddings) │   │   Koordinaten)       │
                          └──────────────────────┘   └──────────────────────┘
```

Eine ausführliche Beschreibung aller Komponenten, Design-Entscheidungen und
Datenflüsse findet sich in [`docs/Architecture.md`](docs/Architecture.md).

## Schnellstart

Die vollständige, klickgenaue Anleitung (inkl. Installation von Docker,
Fehlerbehebung usw.) steht in [`docs/Installation.md`](docs/Installation.md).
Kurzfassung für Nutzer, die Docker bereits installiert haben:

```bash
git clone <dein-fork-oder-verzeichnis> geotrace
cd geotrace
cp .env.example .env

# Demo-Datensatz generieren (synthetische Platzhalterbilder, siehe Hinweis unten)
cd backend
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/generate_demo_dataset.py
python -m scripts.seed_database
deactivate
cd ..

# Gesamte Anwendung starten
docker compose up --build
```

Danach erreichbar unter:

| Dienst | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend-API | http://localhost:8000 |
| Interaktive API-Doku (Swagger) | http://localhost:8000/docs |
| Health-Check | http://localhost:8000/health |

## Projektstruktur

```
geotrace/
├── backend/                  # FastAPI-Backend
│   ├── app/
│   │   ├── core/              # Konfiguration, Exceptions, Logging, Rate-Limiter
│   │   ├── db/                 # SQLAlchemy-Modelle, CRUD, DB-Verbindung
│   │   ├── schemas/            # Pydantic-Request-/Response-Modelle
│   │   ├── services/           # Embedding, Vektorsuche, Standortschätzung, Validierung
│   │   ├── api/routes/         # FastAPI-Endpunkte (/health, /api/v1/locate)
│   │   └── main.py             # FastAPI-App-Setup
│   ├── scripts/                # Demo-Daten, Seeding, Index-Aufbau, Datensatz-Import
│   │   ├── generate_demo_dataset.py
│   │   ├── seed_database.py
│   │   ├── build_faiss_index.py
│   │   ├── import_photos.py    # Eigene Fotos (EXIF/Google-Takeout) automatisiert importieren
│   │   ├── import_wikimedia.py # Wikimedia Commons automatisiert importieren (mit Lizenzprüfung)
│   │   └── dataset_utils.py    # Gemeinsame Hilfsfunktionen der Import-Skripte
│   ├── tests/                  # Unit- & Integrationstests (pytest)
│   └── requirements.txt
├── frontend/                  # React + TypeScript (Vite)
│   └── src/
│       ├── components/         # Upload, Karte, Ergebnis-Karten
│       ├── api/                # Backend-Client
│       └── types/              # TypeScript-Typdefinitionen
├── db/
│   └── init.sql               # PostgreSQL/PostGIS-Schema
├── docs/                       # Ausführliche Dokumentation (siehe unten)
├── docker-compose.yml
└── .env.example
```

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [`docs/Installation.md`](docs/Installation.md) | Klickgenaue Installationsanleitung für Windows/macOS/Linux |
| [`docs/Architecture.md`](docs/Architecture.md) | Systemarchitektur, Datenfluss, Design-Entscheidungen |
| [`docs/API.md`](docs/API.md) | Vollständige API-Referenz aller Endpunkte |
| [`docs/Training.md`](docs/Training.md) | Umgang mit dem ML-Modell, Aufbau eines echten Datensatzes |
| [`docs/Deployment.md`](docs/Deployment.md) | Produktivbetrieb, Skalierung, Konfiguration |
| [`docs/Troubleshooting.md`](docs/Troubleshooting.md) | Typische Fehler und deren Lösung |

## Wichtiger Hinweis zu den Demo-Daten

Der im Repository generierbare Demo-Datensatz (`scripts/generate_demo_dataset.py`)
besteht aus **synthetischen, prozedural erzeugten Platzhalterbildern** – **keinen
echten Fotos**. Das hat rechtliche Gründe (Urheberrecht an echten Fotos bekannter
Orte) und technische Gründe (keine automatisierte Beschaffung echter,
lizenzierter Bilddatensätze in dieser Entwicklungsumgebung möglich). Die
Platzhalterbilder demonstrieren die technische Pipeline zuverlässig, liefern
aber **keine sinnvollen echten Geolokalisierungsergebnisse**.

Für eine reale Anwendung muss die Datenbank mit echten, georeferenzierten
Fotos befüllt werden. Eine detaillierte, Schritt-für-Schritt-Anleitung dazu
(inkl. lizenzkonformer Quellen) findest du in
[`docs/Training.md`](docs/Training.md).

## Sicherheit

GeoTrace berücksichtigt bereits in Phase 1:

- Input-Validierung aller Uploads (Typ, Größe, tatsächliche Bild-Dekodierbarkeit)
- Kollisionssichere, pfad-traversal-sichere Dateinamen
- Schutz vor SQL-Injection durch konsequente Verwendung der SQLAlchemy-ORM-API
- CORS-Beschränkung auf konfigurierte Frontend-Origins
- Rate-Limiting des rechenintensiven `/locate`-Endpunkts
- Strukturiertes Logging ohne Preisgabe interner Stacktraces an Clients
- Sicherheits-HTTP-Header (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`)

Details und Grenzen dieser Maßnahmen: siehe [`docs/Architecture.md`](docs/Architecture.md#sicherheit).

## Lizenz

Dieses Projekt ist als Open-Source-/Bildungsprojekt konzipiert. Füge hier die
Lizenz deiner Wahl hinzu (z.B. MIT, Apache 2.0), bevor du es veröffentlichst.
Beachte, dass die verwendeten Modelle (DINOv2) und Bibliotheken eigene
Lizenzbedingungen haben, die bei einer Weiterverbreitung zu prüfen sind.
