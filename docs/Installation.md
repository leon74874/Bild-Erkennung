# Installation.md – Vollständige Installationsanleitung

Diese Anleitung führt dich Schritt für Schritt durch die Installation aller
Voraussetzungen und den Start von GeoTrace. Jeder Klick und jeder
Terminalbefehl wird erklärt – auch wenn du noch nie mit Docker, Python oder
Node.js gearbeitet hast.

---

## Inhaltsverzeichnis

1. [Voraussetzungen im Überblick](#1-voraussetzungen-im-überblick)
2. [Docker Desktop installieren](#2-docker-desktop-installieren)
3. [Python installieren](#3-python-installieren)
4. [Node.js installieren](#4-nodejs-installieren)
5. [Projekt herunterladen/entpacken](#5-projekt-herunterladenentpacken)
6. [Backend lokal vorbereiten (Demo-Daten erzeugen)](#6-backend-lokal-vorbereiten-demo-daten-erzeugen)
7. [Anwendung mit Docker Compose starten](#7-anwendung-mit-docker-compose-starten)
8. [Funktion testen](#8-funktion-testen)
9. [Eigenen Datensatz aufbauen (echte Fotos)](#9-eigenen-datensatz-aufbauen-echte-fotos)
10. [Alternative: Lokale Entwicklung ohne Docker](#10-alternative-lokale-entwicklung-ohne-docker)
11. [GPU-Beschleunigung (optional)](#11-gpu-beschleunigung-optional)

---

## 1. Voraussetzungen im Überblick

| Software | Mindestversion | Wofür benötigt |
|---|---|---|
| Docker Desktop (oder Docker Engine + Docker Compose unter Linux) | 24.x | Betrieb aller drei Dienste (DB, Backend, Frontend) |
| Python | 3.11 | Backend-Entwicklung, Ausführung der Datensatz-Skripte |
| Node.js | 20.x LTS | Frontend-Entwicklung (nur nötig, falls du am Frontend-Code arbeiten möchtest) |
| Git (optional) | beliebig | Versionskontrolle, Klonen des Repositories |

**Speicherplatz:** Rechne mit mindestens 6–8 GB freiem Speicherplatz
(PyTorch- und Transformers-Pakete sowie das DINOv2-Modell sind mehrere
hundert MB bis wenige GB groß).

**Internetzugang:** Beim ersten Start des Backends wird das DINOv2-Modell
automatisch von HuggingFace heruntergeladen (ca. 350 MB für `dinov2-base`).
Dafür wird eine funktionierende Internetverbindung benötigt.

---

## 2. Docker Desktop installieren

### Windows

1. Öffne deinen Browser und gehe zu `https://www.docker.com/products/docker-desktop/`.
2. Klicke auf den Button **"Download for Windows"**.
3. Warte, bis die Datei `Docker Desktop Installer.exe` heruntergeladen wurde
   (Fortschritt unten im Browser sichtbar).
4. Doppelklicke die heruntergeladene `.exe`-Datei im Download-Ordner.
5. Falls eine Sicherheitsabfrage von Windows erscheint ("Möchten Sie
   zulassen, dass diese App Änderungen vornimmt?"), klicke auf **"Ja"**.
6. Im Installationsfenster: Lasse die Option **"Use WSL 2 instead of
   Hyper-V"** aktiviert (Standard) und klicke auf **"OK"**.
7. Die Installation läuft automatisch durch (dauert einige Minuten).
8. Klicke am Ende auf **"Close and restart"**, um den Rechner neu zu starten.
9. Nach dem Neustart öffnet sich Docker Desktop automatisch. Falls nicht:
   Windows-Suche öffnen → "Docker Desktop" eingeben → Anwendung anklicken.
10. Akzeptiere die Nutzungsbedingungen (Häkchen setzen, "Accept").
11. Du kannst den optionalen Tutorial-Dialog mit dem "X" oben rechts
    schließen.
12. **Testen:** Öffne die Windows-Eingabeaufforderung (Windows-Taste
    drücken, "cmd" eingeben, Enter) und tippe:
    ```
    docker --version
    ```
    Erwartete Ausgabe (Versionsnummer kann abweichen):
    ```
    Docker version 24.0.x, build xxxxxxx
    ```
    Wenn stattdessen `'docker' is not recognized...` erscheint: Docker
    Desktop läuft nicht oder wurde nicht neu gestartet – Docker Desktop
    aus dem Startmenü erneut öffnen und einige Sekunden warten, bis das
    Symbol in der Taskleiste grün/stabil ist.

### macOS

1. Öffne den Browser und gehe zu `https://www.docker.com/products/docker-desktop/`.
2. Klicke auf **"Download for Mac"** und wähle je nach deinem Mac-Chip
   **"Mac with Apple Chip"** (M1/M2/M3) oder **"Mac with Intel Chip"**.
   (Prüfen kannst du das über das Apple-Menü → "Über diesen Mac" →
   "Chip"-Zeile.)
3. Öffne die heruntergeladene `Docker.dmg`-Datei durch Doppelklick.
4. Ziehe im sich öffnenden Fenster das Docker-Symbol per Drag & Drop in
   den "Applications"-Ordner (Pfeil-Symbol zeigt die Richtung).
5. Öffne den "Applications"-Ordner (Finder → Programme) und
   doppelklicke auf "Docker".
6. Bestätige die Sicherheitsabfrage macOS' mit **"Öffnen"**.
7. Docker fragt beim ersten Start nach Systemberechtigungen – gib dein
   Mac-Passwort ein und bestätige mit **"OK"**.
8. Warte, bis das Docker-Symbol in der Menüleiste (oben rechts) nicht mehr
   pulsiert, sondern stabil angezeigt wird.
9. **Testen:** Öffne das Terminal (Spotlight mit `Cmd+Leertaste`,
   "Terminal" eingeben, Enter) und tippe:
   ```
   docker --version
   ```

### Linux (Ubuntu/Debian-basiert)

1. Terminal öffnen (`Strg+Alt+T`).
2. Alte Docker-Versionen entfernen (falls vorhanden):
   ```bash
   sudo apt-get remove docker docker-engine docker.io containerd runc
   ```
3. Paketquellen aktualisieren und Voraussetzungen installieren:
   ```bash
   sudo apt-get update
   sudo apt-get install -y ca-certificates curl gnupg
   ```
4. Docker's offiziellen GPG-Schlüssel hinzufügen:
   ```bash
   sudo install -m 0755 -d /etc/apt/keyrings
   curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
   sudo chmod a+r /etc/apt/keyrings/docker.gpg
   ```
5. Docker-Repository hinzufügen:
   ```bash
   echo \
     "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
     $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
     sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
   ```
6. Docker Engine, CLI und Compose-Plugin installieren:
   ```bash
   sudo apt-get update
   sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
   ```
7. Deinen Benutzer zur `docker`-Gruppe hinzufügen (damit `sudo` nicht bei
   jedem Docker-Befehl nötig ist):
   ```bash
   sudo usermod -aG docker $USER
   ```
8. **Wichtig:** Melde dich ab und wieder an (oder starte den Rechner neu),
   damit die Gruppenmitgliedschaft wirksam wird.
9. **Testen:**
   ```bash
   docker --version
   docker compose version
   ```

---

## 3. Python installieren

Wird benötigt, um die Datensatz-Skripte (`generate_demo_dataset.py`,
`seed_database.py`) lokal auszuführen, sowie für die Backend-Entwicklung
außerhalb von Docker.

### Windows

> **Wichtiger Hinweis vor der Installation:** Verwende gezielt **Python
> 3.11** (nicht die jeweils neueste verfügbare Version wie 3.13/3.14).
> Für sehr neue Python-Versionen existieren zu den in
> `backend/requirements.txt` gepinnten Paketversionen (u.a. `numpy`,
> `torch`, `faiss-cpu`) teils noch keine vorgefertigten Windows-Wheels.
> pip versucht dann, aus dem Quellcode zu kompilieren, was einen
> C-Compiler (Visual Studio Build Tools) voraussetzt und in der Praxis zu
> Fehlern wie `Unknown compiler(s)` oder `pg_config executable not found`
> führt (siehe `docs/Troubleshooting.md`). Mit Python 3.11 tritt dieses
> Problem nicht auf.

1. Browser öffnen, zu `https://www.python.org/downloads/release/python-3119/`
   gehen (bewusst diese Version, nicht die allgemeine Download-Seite mit
   der jeweils neuesten Version).
2. Ganz unten auf der Seite **"Windows installer (64-bit)"** herunterladen.
3. Installer (`python-3.x.x-amd64.exe`) im Download-Ordner öffnen.
4. **SEHR WICHTIG:** Im ersten Installationsdialog unten die Checkbox
   **"Add python.exe to PATH"** aktivieren (sonst funktioniert `python`
   später nicht im Terminal!).
5. Auf **"Install Now"** klicken.
6. Nach Abschluss: **"Close"** klicken.
7. **Testen:** Neue Eingabeaufforderung öffnen (wichtig: eine NEUE, nicht
   eine bereits offene) und eingeben:
   ```
   python --version
   pip --version
   ```
   Falls `python` nicht gefunden wird: Rechner neu starten (PATH-Variable
   wird erst nach Neustart vollständig übernommen).

### macOS

1. Am einfachsten über Homebrew (Paketmanager). Falls Homebrew noch nicht
   installiert ist, im Terminal:
   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```
   Folge den Anweisungen im Terminal (ggf. Passwort eingeben, Enter
   drücken bei Bestätigungsabfragen).
2. Python installieren:
   ```bash
   brew install python@3.11
   ```
3. **Testen:**
   ```bash
   python3 --version
   pip3 --version
   ```

### Linux

Meist bereits vorinstalliert. Prüfen mit `python3 --version`. Falls nicht
vorhanden oder zu alt:
```bash
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv
```

---

## 4. Node.js installieren

Wird nur benötigt, wenn du **direkt am Frontend-Code** arbeiten möchtest
(z.B. `npm run dev`). Für den reinen Betrieb per `docker compose up` ist
Node.js NICHT auf deinem Rechner nötig (es läuft dann nur im Container).

### Windows / macOS

1. Browser öffnen, zu `https://nodejs.org/` gehen.
2. Die **LTS-Version** (aktuell 20.x) herunterladen (großer grüner Button).
3. Installer ausführen, bei allen Dialogen **"Next"** bzw. **"Weiter"**
   klicken, Standardoptionen belassen, am Ende **"Install"** bzw.
   **"Finish"**.
4. **Testen** (neues Terminal/neue Eingabeaufforderung öffnen):
   ```
   node --version
   npm --version
   ```

### Linux

```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt-get install -y nodejs
node --version
```

---

## 5. Projekt herunterladen/entpacken

Falls du das Projekt als `.zip` erhalten hast:

1. Rechtsklick auf die `geotrace.zip`-Datei.
2. **Windows:** "Alle extrahieren..." wählen, Zielordner bestätigen,
   "Extrahieren" klicken.
   **macOS:** Doppelklick auf die `.zip`-Datei entpackt sie automatisch
   im selben Ordner.
3. Öffne ein Terminal/eine Eingabeaufforderung und wechsle in den
   entpackten Ordner:
   ```bash
   cd Pfad/zu/geotrace
   ```

Falls du Git verwendest:
```bash
git clone <repository-url> geotrace
cd C:\Users\Dr. Uedelhoven\Downloads\geotrace-phase1\geotrace
```

---

## 6. Backend lokal vorbereiten (Demo-Daten erzeugen)

Diese Schritte erzeugen den synthetischen Demo-Datensatz und befüllen die
Datenbank sowie den Vektorindex, damit die Anwendung nach dem Start sofort
verwendbar ist.

1. In das Backend-Verzeichnis wechseln:
   ```bash
   cd backend
   ```
2. Virtuelle Umgebung erstellen (empfohlen, isoliert Python-Pakete von
   deinem restlichen System):
   ```bash
   python3 -m venv .venv
   ```
   (Windows: `py -3.11 -m venv .venv`)
3. Virtuelle Umgebung aktivieren:
   - **Windows (cmd):** `.venv\Scripts\activate.bat`
   - **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
     (Falls eine Fehlermeldung zu "ExecutionPolicy" erscheint: PowerShell
     als Administrator öffnen und einmalig ausführen:
     `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`)
   - **macOS/Linux:** `source .venv/bin/activate`

   Erfolgreich aktiviert erkennst du an `(.venv)` am Anfang der Zeile im
   Terminal.
4. Abhängigkeiten installieren (dies lädt u.a. PyTorch herunter, kann
   je nach Internetgeschwindigkeit einige Minuten dauern):
   ```bash
   pip install -r requirements.txt
   ```
5. `.env`-Datei anlegen:
   ```bash
   cp .env.example .env
   ```
   (Windows cmd: `copy .env.example .env`)
6. Demo-Bilder generieren:
   ```bash
   python scripts/generate_demo_dataset.py
   ```
   Erwartete Ausgabe: 12 Zeilen `[OK] Demo-Bild erzeugt: ...` sowie ein
   abschließender Hinweis, dass es sich um synthetische Platzhalterbilder
   handelt.
7. **Datenbank starten** (nur die DB, noch nicht das gesamte System):
   Im Projekt-Root-Verzeichnis (einen Ordner höher):
   ```bash
   cd ..
   cp .env.example .env
   docker compose up -d db
   ```
   Warte ca. 10-15 Sekunden, bis die Datenbank vollständig gestartet ist.
   Prüfen mit:
   ```bash
   docker compose ps
   ```
   In der Spalte "STATUS" sollte bei `geotrace-db` etwas wie
   `Up X seconds (healthy)` stehen.
8. Zurück ins Backend-Verzeichnis und Datenbank befüllen:
   ```bash
   cd backend
   python -m scripts.seed_database
   ```
   Dies berechnet für jedes Demo-Bild ein echtes DINOv2-Embedding (beim
   ersten Aufruf wird dafür automatisch das Modell heruntergeladen - das
   kann einige Minuten dauern) und speichert Metadaten + Vektoren.
   Erwartete Abschlusszeile:
   ```
   Seeding abgeschlossen. 12 Bilder eingefügt. Vektorindex-Größe: 12
   ```
9. Virtuelle Umgebung wieder verlassen (optional):
   ```bash
   deactivate
   ```

---

## 7. Anwendung mit Docker Compose starten

Zurück im Projekt-Root-Verzeichnis:

```bash
cd ..   # falls noch im backend/-Verzeichnis
docker compose up --build
```

Was passiert dabei:

1. Docker Compose liest `docker-compose.yml` und `.env`.
2. Falls noch nicht geschehen, werden die Backend- und Frontend-Images
   gebaut (`--build`) – das dauert beim ersten Mal einige Minuten.
3. Alle drei Container (db, backend, frontend) werden gestartet.
4. Im Terminal siehst du die Logs aller Container live (farblich nach
   Container getrennt).

**Warten auf Bereitschaft:** Warte, bis in den Logs eine Zeile wie
`Uvicorn running on http://0.0.0.0:8000` erscheint – erst dann ist das
Backend einsatzbereit.

Zum Beenden: `Strg+C` im Terminal drücken. Zum vollständigen Stoppen und
Entfernen der Container:
```bash
docker compose down
```
(Die Daten in den Docker-Volumes bleiben dabei erhalten.)

---

## 8. Funktion testen

1. Browser öffnen, zu `http://localhost:5173` navigieren.
2. Du solltest die GeoTrace-Oberfläche mit einer Upload-Fläche sehen.
3. Ziehe eines der generierten Demo-Bilder aus
   `backend/data/images/` (z.B. `demo_000_paris.jpg`) in das Upload-Feld,
   oder klicke darauf und wähle die Datei aus.
4. Nach kurzer Verarbeitungszeit solltest du sehen:
   - eine geschätzte Position mit Konfidenzwert und Begründung,
   - eine Karte mit Markierungen,
   - eine Liste ähnlicher Referenzbilder.
5. Alternativ kannst du das Backend direkt über die interaktive
   API-Dokumentation testen: `http://localhost:8000/docs` öffnen, den
   Endpunkt `POST /api/v1/locate` aufklappen, "Try it out" klicken, eine
   Bilddatei auswählen und "Execute" klicken.

---

## 9. Eigenen Datensatz aufbauen (echte Fotos)

**Dies kann nicht vollautomatisch für dich erledigt werden** (Beschaffung
lizenzierter/eigener Bilddaten erfordert zwangsläufig deine Mitwirkung),
aber die Koordinaten-Erfassung selbst ist bereits automatisiert:

- **Eigene Fotos** (inkl. Google-Fotos-Export via Google Takeout):
  ```bash
  cd backend
  python -m scripts.import_photos --source-dir "C:\Pfad\zu\Fotos" --dry-run
  ```
- **Wikimedia Commons** (automatischer Download lizenzfreier Bilder):
  ```bash
  python -m scripts.import_wikimedia --lat 48.1374 --lon 11.5755 --radius 2000 --dry-run
  ```

Beide Skripte tragen die Koordinaten automatisch in
`backend/data/locations.json` ein - eine manuelle Eingabe ist nicht mehr
nötig. Vollständige Anleitung, Optionen und Hintergründe (u.a. warum ein
direkter Google-Photos-API-Zugriff seit 2025 nicht mehr möglich ist):
siehe [`docs/Training.md`](Training.md), Abschnitt 3.

Nach jedem Import:
```bash
python -m scripts.seed_database
```

Je größer und vielfältiger dein Datensatz, desto sinnvoller werden die
Standortschätzungen. Weitere Hinweise: [`docs/Training.md`](Training.md).

---

## 10. Alternative: Lokale Entwicklung ohne Docker

### Backend

```bash
cd backend
source .venv/bin/activate   # siehe Schritt 6
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Voraussetzung: eine erreichbare PostgreSQL/PostGIS-Instanz gemäß
`DATABASE_URL` in `backend/.env` (z.B. per `docker compose up -d db`
gestartet).

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Öffnet einen Entwicklungsserver mit Hot-Reload unter `http://localhost:5173`.

---

## 11. GPU-Beschleunigung (optional)

Standardmäßig läuft die DINOv2-Inferenz auf der CPU (`EMBEDDING_DEVICE=cpu`
in der `.env`). Das ist für Phase 1 und kleine Datensätze ausreichend, aber
spürbar langsamer als mit GPU.

Falls eine NVIDIA-GPU mit installierten Treibern und
NVIDIA Container Toolkit verfügbar ist:

1. NVIDIA Container Toolkit installieren (Linux):
   ```bash
   sudo apt-get install -y nvidia-container-toolkit
   sudo systemctl restart docker
   ```
2. In der `.env`-Datei setzen: `EMBEDDING_DEVICE=cuda`
3. In `docker-compose.yml` beim `backend`-Service folgenden Block
   ergänzen (unterhalb von `environment:`):
   ```yaml
       deploy:
         resources:
           reservations:
             devices:
               - driver: nvidia
                 count: 1
                 capabilities: [gpu]
   ```
4. `docker compose up --build` erneut ausführen.

Ohne verfügbare GPU wird automatisch auf CPU zurückgefallen (siehe
`app/services/embedding_service.py`) – ein Absturz tritt nicht auf.
