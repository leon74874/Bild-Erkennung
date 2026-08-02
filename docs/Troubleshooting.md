# Troubleshooting.md – Typische Fehler und Lösungen

Diese Sammlung enthält häufige Probleme beim Aufbau und Betrieb von
GeoTrace, inklusive Fehlern, die während der Entwicklung dieses Projekts
tatsächlich reproduziert und gelöst wurden.

---

## Docker / Infrastruktur

### Fehler: `Cannot connect to the Docker daemon`

**Ursache:** Docker Desktop läuft nicht.

**Lösung:**
1. Docker Desktop öffnen (Windows: Startmenü, macOS: Applications-Ordner).
2. Warten, bis das Docker-Symbol in der Taskleiste/Menüleiste stabil
   (nicht mehr pulsierend) angezeigt wird.
3. Befehl erneut ausführen: `docker --version`

### Fehler: `port is already allocated` (z.B. Port 5432, 8000 oder 5173)

**Ursache:** Ein anderer Prozess (z.B. eine bereits lokal laufende
PostgreSQL-Installation) belegt bereits den Port.

**Lösung, Option A – belegenden Prozess finden und beenden:**
```bash
# Linux/macOS:
lsof -i :5432
# Windows (PowerShell):
netstat -ano | findstr :5432
```
Den entsprechenden Prozess beenden oder den lokalen Dienst stoppen.

**Lösung, Option B – Port in `docker-compose.yml` ändern**, z.B.:
```yaml
ports:
  - "5433:5432"   # Host-Port 5433 statt 5432
```

### Fehler: `init.sql` wird nicht ausgeführt / PostGIS-Erweiterung fehlt

**Ursache:** PostgreSQL führt Skripte unter
`/docker-entrypoint-initdb.d/` **nur beim allerersten Start mit leerem
Datenverzeichnis** aus. Wurde der `db`-Container bereits einmal mit einem
anderen (oder leeren) Schema gestartet, wird `init.sql` bei
nachfolgenden Starts übersprungen.

**Lösung:**
```bash
docker compose down
docker volume rm geotrace_geotrace_db_data   # ACHTUNG: löscht alle DB-Daten!
docker compose up -d db
```
Der genaue Volume-Name kann leicht abweichen – mit `docker volume ls`
den korrekten Namen ermitteln (Präfix meist `<projektordnername>_`).

---

## Backend

### Fehler: `ModuleNotFoundError: No module named 'psycopg2'`

**Ursache:** SQLAlchemy lädt den PostgreSQL-Treiber (`psycopg2`) bereits
beim Erstellen der Datenbank-Engine, nicht erst bei der ersten
Verbindung. Ist `psycopg2-binary` nicht installiert, schlägt bereits der
Import von `app.db.database` (und damit der gesamten Anwendung) fehl.
**Dieser Fehler wurde während der Entwicklung dieses Projekts tatsächlich
reproduziert**, als versucht wurde, die Anwendung mit einem unvollständig
installierten `requirements.txt` zu starten.

**Lösung:**
```bash
pip install -r requirements.txt
```
Stelle sicher, dass die komplette `requirements.txt` installiert wurde,
nicht nur einzelne Pakete.

### Fehler: `EmbeddingGenerationError: PyTorch und/oder Transformers sind nicht installiert`

**Ursache:** `torch` bzw. `transformers` fehlen in der aktiven Python-Umgebung.

**Lösung:**
1. Prüfen, ob die virtuelle Umgebung aktiviert ist (Prompt beginnt mit
   `(.venv)`).
2. `pip install -r requirements.txt` erneut ausführen.
3. Bei sehr langsamer/instabiler Internetverbindung: `pip install torch
   --timeout 120` mit erhöhtem Timeout versuchen.

### Fehler: Sehr langer erster Request an `/api/v1/locate` (mehrere Minuten)

**Ursache:** Das DINOv2-Modell wird beim allerersten Aufruf herunter-
geladen (Lazy Loading, siehe `docs/Architecture.md`). Nachfolgende
Requests sind deutlich schneller, da das Modell dann im Arbeitsspeicher
gehalten wird.

**Lösung:** Kein Fehler im eigentlichen Sinne – abwarten. Falls der
Download dauerhaft hängt: Internetverbindung prüfen, ggf. Backend-Logs
mit `docker compose logs -f backend` beobachten.

### Fehler: `503 Service Unavailable – Der Vektorindex ist leer`

**Ursache:** Die Datenbank/der Vektorindex wurden noch nicht befüllt.

**Lösung:**
```bash
cd backend
source .venv/bin/activate
python scripts/generate_demo_dataset.py   # falls noch nicht geschehen
python -m scripts.seed_database
```

### Fehler: FAISS lässt sich nicht installieren (z.B. auf exotischen CPU-Architekturen)

**Ursache:** `faiss-cpu` stellt nicht für jede Plattform/Architektur
vorgefertigte Wheels bereit.

**Lösung:** GeoTrace fällt automatisch auf eine reine NumPy-Implementierung
zurück (siehe `app/services/vector_index_service.py`,
`create_vector_index_service()`). Die Anwendung funktioniert weiterhin
vollständig – für sehr große Datenmengen (> einige zehntausend Bilder)
ist die Performance jedoch geringer. Alternativ: `VECTOR_BACKEND=numpy`
explizit in der `.env` setzen, um Verwirrung durch fehlgeschlagene
FAISS-Importversuche im Log zu vermeiden.

### Fehler: `CORS-Fehler` im Browser (z.B. "No 'Access-Control-Allow-Origin' header")

**Ursache:** Die Frontend-Origin ist nicht in `CORS_ORIGINS` des Backends
eingetragen.

**Lösung:** In `.env` (Root) bzw. `backend/.env`:
```
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```
**Wichtig:** Muss gültiges JSON sein (eckige Klammern, doppelte
Anführungszeichen) – ein einfacher kommaseparierter String ohne
JSON-Syntax wird nicht korrekt geparst. Nach Änderung: Backend neu
starten (`docker compose restart backend`).

---

## Frontend

### Fehler: Frontend zeigt Daten des falschen Backends / `VITE_API_BASE_URL`-Änderung wirkt nicht

**Ursache:** `VITE_API_BASE_URL` ist eine **Build-Zeit-Variable** von
Vite. Sie wird beim `npm run build` fest in die erzeugten JavaScript-
Dateien eingebettet und kann danach nicht mehr zur Laufzeit des
laufenden Containers geändert werden – eine `environment:`-Einstellung
in `docker-compose.yml` für den `frontend`-Service hat **keinen Effekt**
auf ein bereits gebautes Image.

**Lösung:**
```bash
# .env anpassen, dann:
docker compose up --build frontend
```
Der Parameter muss über `build.args` (nicht `environment`) an den
Docker-Build übergeben werden – dies ist in der mitgelieferten
`docker-compose.yml` bereits korrekt so konfiguriert.

### Fehler: Kartenkacheln (OpenStreetMap) werden nicht angezeigt, nur graue Flächen

**Ursache:** Meist fehlendes Leaflet-CSS oder falsche Container-Höhe
(Leaflet benötigt einen Container mit expliziter Höhe).

**Lösung:** Prüfen, dass `import "leaflet/dist/leaflet.css";` in
`MapView.tsx` vorhanden ist (ist es in der mitgelieferten Implementierung
bereits) und dass die CSS-Klasse `.map-view` eine feste Höhe hat (siehe
`App.css`, `.map-view { height: 360px; ... }`).

### Fehler: Marker-Icons werden nicht angezeigt (kaputtes Bild-Symbol auf der Karte)

**Ursache:** Bekanntes Problem von `react-leaflet` in Bundler-Umgebungen
wie Vite: Die Standard-Icon-Pfade werden relativ zum CSS erwartet und
nicht automatisch aufgelöst.

**Lösung:** Bereits in `MapView.tsx` durch expliziten Import der
Icon-Bilder und `L.Icon.Default.mergeOptions({...})` gelöst. Falls das
Problem dennoch auftritt: sicherstellen, dass `leaflet` und
`@types/leaflet` in der korrekten Version installiert sind
(`npm install` erneut ausführen).

---

## Tests

### Fehler: Tests schlagen mit Import-Fehlern fehl (`ModuleNotFoundError: No module named 'app'`)

**Ursache:** `pytest` wurde nicht aus dem `backend/`-Verzeichnis heraus
aufgerufen, oder `pytest.ini` fehlt/ist nicht auffindbar.

**Lösung:**
```bash
cd backend   # WICHTIG: aus diesem Verzeichnis heraus ausführen
pytest
```
Die mitgelieferte `pytest.ini` setzt `pythonpath = .`, wodurch das
`backend/`-Verzeichnis automatisch zu `sys.path` hinzugefügt wird.

### Hinweis: Tests benötigen keine echte PostgreSQL-Instanz

Die Test-Suite verwendet bewusst eine In-Memory-SQLite-Datenbank sowie
Test-Doubles für Embedding- und Vektorindex-Service (siehe
`backend/tests/conftest.py`), damit Tests schnell und ohne
Docker/GPU-Abhängigkeit laufen. Das ist kein Fehler, sondern
beabsichtigtes Testdesign (siehe `docs/Architecture.md`).

---

## Allgemein

### Wie finde ich heraus, was schiefgelaufen ist?

1. **Backend-Logs ansehen:**
   ```bash
   docker compose logs -f backend
   ```
   bzw. lokal: `backend/logs/geotrace.log`
2. **Health-Check aufrufen:**
   ```bash
   curl http://localhost:8000/health
   ```
3. **Interaktive API-Doku nutzen** (`http://localhost:8000/docs`), um
   Endpunkte isoliert zu testen und die genaue Fehlermeldung zu sehen.
4. **Container-Status prüfen:**
   ```bash
   docker compose ps
   ```

Wenn ein Problem hier nicht aufgeführt ist, hilft in der Regel ein
Blick in die Backend-Logs (Schritt 1) weiter – GeoTrace loggt bewusst
ausführlich (siehe `app/core/logging_config.py`), gibt dem Client aber
aus Sicherheitsgründen nur generische Fehlermeldungen zurück (siehe
`app/main.py`, `unhandled_exception_handler`).
