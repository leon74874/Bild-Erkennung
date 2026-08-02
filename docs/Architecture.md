# Architecture.md – Systemarchitektur

## 1. Überblick

GeoTrace folgt einer klassischen Drei-Schichten-Architektur mit klarer
Trennung von Frontend, Backend-API und Datenhaltung:

```
┌────────────────────┐        REST/JSON (HTTPS)       ┌──────────────────────────┐
│      Frontend        │ ─────────────────────────────► │         Backend            │
│  React + TypeScript  │ ◄───────────────────────────── │     FastAPI (Python)       │
│  (nginx, statisch)    │                                  └────────────┬─────────────┘
└────────────────────┘                                               │
                                                     ┌──────────────────┼───────────────────┐
                                                     │                                        │
                                        ┌────────────▼────────────┐         ┌────────────────▼────────────┐
                                        │   Vektorindex-Service      │         │   PostgreSQL + PostGIS       │
                                        │   (FAISS / NumPy-Fallback)  │         │   (relationale Metadaten)    │
                                        └────────────┬────────────┘         └───────────────────────────────┘
                                                     │
                                        ┌────────────▼────────────┐
                                        │   Embedding-Service        │
                                        │   (DINOv2, PyTorch)         │
                                        └─────────────────────────┘
```

## 2. Komponenten im Detail

### 2.1 Frontend (React + TypeScript)

- **Build-Tool:** Vite (schneller Dev-Server, optimierte Production-Builds)
- **Zustandsverwaltung:** lokaler React-State (`useState`) – für den
  Funktionsumfang von Phase 1 ausreichend; kein globaler State-Manager
  (Redux/Zustand) nötig.
- **Kartenvisualisierung:** `react-leaflet` mit OpenStreetMap-Kacheln
  (keine Cloud-Anbieter-Abhängigkeit, keine API-Keys nötig).
- **Kommunikation:** `axios`-basierter API-Client (`src/api/client.ts`),
  der Multipart-Form-Data-Uploads an das Backend sendet.

### 2.2 Backend (FastAPI)

Verzeichnisstruktur nach Verantwortlichkeit organisiert (Schichtenarchitektur):

| Schicht | Verzeichnis | Verantwortung |
|---|---|---|
| API/Präsentation | `app/api/` | HTTP-Endpunkte, Request-/Response-Handling, Dependency-Injection |
| Anwendungslogik | `app/services/` | Bildvalidierung, Embedding-Erzeugung, Vektorsuche, Standortschätzung |
| Domäne/Persistenz | `app/db/` | ORM-Modelle, CRUD-Operationen, DB-Verbindung |
| Querschnittsbelange | `app/core/` | Konfiguration, Logging, Exceptions, Rate-Limiting |

**Dependency Injection:** Alle Services werden über FastAPIs `Depends()`
in die Routen injiziert (`app/api/deps.py`), statt sie direkt zu
importieren und aufzurufen. Das ermöglicht das gefahrlose Austauschen von
Implementierungen in Tests (siehe `backend/tests/conftest.py`), ohne den
Produktivcode zu verändern.

### 2.3 Embedding-Erzeugung (DINOv2)

DINOv2 (Meta AI, 2023) ist ein selbstüberwacht trainierter Vision
Transformer. Für ein Eingabebild liefert er im sogenannten CLS-Token eine
768-dimensionale (bei `dinov2-base`) globale Bildrepräsentation. Visuell
ähnliche Bilder (gleiches Gebäude, gleicher Platz, ähnliche Perspektive)
erzeugen Vektoren, die im Embedding-Raum nah beieinanderliegen – das ist
die Grundannahme, auf der die gesamte Ähnlichkeitssuche aufbaut.

**Design-Entscheidung "Lazy Loading":** Das Modell wird nicht beim
Programmstart geladen, sondern erst beim ersten tatsächlichen Aufruf. Das
beschleunigt den Serverstart und entkoppelt Endpunkte, die kein ML-Modell
benötigen (z.B. `/health`), von der (unter Umständen zeitaufwändigen)
Modellinitialisierung.

### 2.4 Vektorsuche (FAISS mit NumPy-Fallback)

Implementiert als **Strategy-Pattern** (`app/services/vector_index_service.py`):
eine abstrakte Basisklasse `VectorIndexService` mit zwei Implementierungen.

- **FaissVectorIndexService:** nutzt `IndexFlatIP` (exakte Suche über das
  Skalarprodukt) innerhalb eines `IndexIDMap`, um FAISS-interne IDs auf
  die Datenbank-IDs abzubilden. Sehr performant, auch bei großen
  Datenmengen.
- **NumpyVectorIndexService:** Brute-Force-Suche mittels
  Matrix-Multiplikation. Wird automatisch verwendet, falls FAISS nicht
  installiert werden kann (Plattformkompatibilität) oder für kleine
  Prototyp-Datenmengen, bei denen der Geschwindigkeitsunterschied
  vernachlässigbar ist.

Da alle Embeddings bereits L2-normalisiert werden, entspricht das
Skalarprodukt zweier Vektoren direkt der **Kosinus-Ähnlichkeit** – es ist
also kein separater Normalisierungsschritt bei der Suche nötig.

### 2.5 Standortschätzung (regelbasiert, ohne LLM)

Bewusste Design-Entscheidung für Phase 1: **kein LLM, kein komplexes
probabilistisches Modell.** Stattdessen ein einfacher, vollständig
nachvollziehbarer Algorithmus (`app/services/location_estimator.py`):

1. Gewichteter geografischer Mittelpunkt der Top-K-Treffer (Gewicht =
   visuelle Ähnlichkeit)
2. Geografischer Streuradius der Treffer um diesen Mittelpunkt
   (Haversine-Distanz)
3. Konfidenzwert als gewichtete Kombination aus Top-1-Ähnlichkeit (60 %)
   und geografischer Übereinstimmung der Treffer (40 %)
4. Template-basierte Textbegründung, die diese Faktoren zusammenfasst

Dieser Ansatz ist transparent, deterministisch, testbar und ohne externe
API-Abhängigkeit (kein LLM-API-Call nötig) – ideal für einen
nachvollziehbaren Prototyp. Grenzen dieses Ansatzes (z.B. naive
Mittelpunktsberechnung bei global verteilten Treffern) sind im Code
dokumentiert und werden unter "Verbesserungsvorschläge" weiter unten
aufgegriffen.

### 2.6 Datenhaltung

- **PostgreSQL + PostGIS:** relationale Metadaten (Dateiname, Koordinaten,
  Ortsname, Lizenz) sowie eine `GEOGRAPHY(POINT, 4326)`-Spalte für
  zukünftige native räumliche Abfragen (siehe `db/init.sql`).
- **Vektorindex (FAISS/NumPy):** die eigentlichen Bild-Embeddings, getrennt
  von der relationalen DB gespeichert und über die Spalte `faiss_id`
  verknüpft.

**Warum getrennte Speicherung von Embeddings und Metadaten?** FAISS ist auf
sehr schnelle Vektor-Ähnlichkeitssuche spezialisiert, aber nicht als
allgemeine Datenbank für strukturierte Metadaten geeignet. PostgreSQL ist
umgekehrt hervorragend für relationale/räumliche Abfragen, aber nicht für
Ähnlichkeitssuche über hochdimensionale Vektoren optimiert. Die Kombination
beider Systeme nutzt die jeweiligen Stärken.

## 3. Datenfluss einer Anfrage (`POST /api/v1/locate`)

1. Client sendet Bild als `multipart/form-data`.
2. `image_validation.py` prüft Typ, Größe und tatsächliche Dekodierbarkeit.
3. `embedding_service.py` erzeugt ein 768-dimensionales, normalisiertes
   Embedding.
4. `vector_index_service.py` sucht die `top_k` ähnlichsten Vektoren
   (Kosinus-Ähnlichkeit).
5. Für jede gefundene ID wird der zugehörige Datensatz aus PostgreSQL
   geladen (`crud.py`).
6. `location_estimator.py` berechnet aus den Treffern eine Schätzung samt
   Begründung.
7. Alles wird als `LocateResponse`-JSON zurückgegeben.

## 4. Sicherheit

| Maßnahme | Umsetzung |
|---|---|
| Input-Validierung | `image_validation.py`: Typ-Allowlist, Größenlimit, echte Bild-Dekodierung, Dimensionsbegrenzung |
| Sichere Dateinamen | UUID-basierte Speichernamen, kein Path-Traversal über Client-Dateinamen |
| SQL-Injection-Schutz | Ausschließlich parametrisierte SQLAlchemy-ORM-Queries, keine String-Konkatenation |
| CORS | Nur konfigurierte Frontend-Origins zugelassen (`CORS_ORIGINS`) |
| Rate-Limiting | `slowapi`, konfigurierbar über `RATE_LIMIT_LOCATE` (Standard: 10/Minute pro IP) |
| Fehlerbehandlung | Generische 500-Antworten an Clients, vollständige Stacktraces nur im Server-Log |
| HTTP-Sicherheits-Header | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` |
| Logging | Strukturiertes Logging (Konsole + rotierende Datei), keine sensiblen Daten im Log |

**Bekannte Grenzen (für Produktivbetrieb zu ergänzen):** keine
Authentifizierung/Autorisierung (Phase 1 ist als lokaler Prototyp gedacht),
Rate-Limiting ist In-Memory (nicht Multi-Instanz-fähig ohne Redis), keine
Verschlüsselung ruhender Daten. Siehe [`Deployment.md`](Deployment.md) für
produktionsreife Ergänzungen.

## 5. Verbesserungsvorschläge (für spätere Phasen)

- **Sphärische statt naive Mittelpunktsberechnung:** Bei stark verstreuten
  Treffern (z.B. nahe der Datumsgrenze) liefert die aktuelle, einfache
  gewichtete Mittelung von Breiten-/Längengraden verzerrte Ergebnisse. Eine
  Mittelung über kartesische 3D-Koordinaten auf der Einheitskugel wäre
  robuster.
- **GeoAlchemy2-Integration:** Aktuell wird die PostGIS-`geom`-Spalte nur
  über rohes SQL/Trigger gepflegt, nicht im SQLAlchemy-ORM gemappt (bewusste
  Entscheidung für SQLite-Testkompatibilität). Für native, ORM-basierte
  räumliche Abfragen (z.B. "alle Bilder im Umkreis von X km") könnte
  GeoAlchemy2 ergänzt werden.
  - **Auto-generierte TypeScript-Typen:** Aktuell werden die Frontend-Typen
  manuell synchron zu den Backend-Pydantic-Schemas gehalten. Ein Tool wie
  `openapi-typescript` könnte diese automatisch aus der OpenAPI-Spezifikation
  generieren.
- **Approximative Vektorsuche (ANN):** Für sehr große Datensätze (Millionen
  Bilder) könnte `IndexFlatIP` durch einen approximativen FAISS-Indextyp
  (z.B. `IndexIVFFlat`, HNSW) ersetzt werden, um die Suchzeit weiter zu
  reduzieren.
- **Verteiltes Rate-Limiting:** Für Multi-Instanz-Deployments sollte
  `slowapi` mit einem Redis-Backend statt In-Memory-Speicher konfiguriert
  werden.
- **Authentifizierung:** API-Key- oder OAuth2-basierte Zugriffskontrolle für
  einen öffentlich erreichbaren Produktivbetrieb.
- **Persistierung der Embeddings in der DB:** Aktuell werden Embeddings nur
  im Vektorindex gehalten; ein Verlust der Indexdatei erfordert eine
  Neuberechnung aus den Bilddateien (siehe `build_faiss_index.py`). Eine
  zusätzliche Speicherung der Roh-Embeddings in der DB (z.B. als `bytea`)
  würde das robuster machen, auf Kosten von mehr Speicherplatz.
