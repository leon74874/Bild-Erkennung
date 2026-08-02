# Training.md – Modell, Datensatz und zukünftiges Training

## 1. Status in Phase 1: Kein eigenes Training

GeoTrace verwendet in Phase 1 ein **vortrainiertes, nicht angepasstes**
DINOv2-Modell (`facebook/dinov2-base` von Meta AI) ausschließlich zur
**Embedding-Erzeugung**. Es findet **kein eigenes Training oder Fine-Tuning**
statt – das ist laut Projektplan explizit erst für eine spätere Phase
vorgesehen.

**Warum ist das sinnvoll?** DINOv2 wurde selbstüberwacht auf einem sehr
großen, diversen Bilddatensatz trainiert und liefert bereits "out of the
box" allgemein nutzbare visuelle Repräsentationen, die für
Ähnlichkeitssuche gut geeignet sind – ganz ohne eigenes Training. Das macht
Phase 1 schnell umsetzbar und benötigt keine GPU-Trainingsinfrastruktur.

## 2. Warum kein echter Foto-Datensatz automatisch mitgeliefert wird

**Dies ist eine bewusste, dokumentierte Einschränkung – kein Versehen.**

Gründe, warum GeoTrace nicht automatisch mit einem Datensatz echter,
georeferenzierter Fotos ausgeliefert wird:

1. **Urheberrecht:** Fotos bekannter Orte (Sehenswürdigkeiten, Städte etc.)
   unterliegen in aller Regel dem Urheberrecht der Fotografen bzw. der
   Plattformen, auf denen sie veröffentlicht wurden. Ein automatisiertes
   Herunterladen, Bündeln und Weiterverbreiten dieser Bilder ohne Prüfung
   der individuellen Lizenzbedingungen ist nicht zulässig.
2. **Technische Einschränkung der Entwicklungsumgebung:** Foto-Plattformen
   (Mapillary, Flickr, Wikimedia Commons, Google Street View o.ä.) sind aus
   der isolierten Build-/Entwicklungsumgebung dieses Projekts heraus nicht
   erreichbar.
3. **Datenqualität:** Ein sinnvoller, für Geolokalisierung nützlicher
   Datensatz braucht Sorgfalt bei Auswahl, Georeferenzierung und
   Qualitätssicherung – das ist inhärent eine manuelle bzw.
   halbautomatische Aufgabe, kein reines Programmierproblem.

**Was stattdessen mitgeliefert wird:** Ein Skript
(`scripts/generate_demo_dataset.py`), das rein prozedural generierte,
abstrakte Platzhalterbilder erzeugt (Farbverläufe + geometrische Formen,
deterministisch pro Ortsname). Diese demonstrieren zuverlässig, dass die
technische Pipeline (Upload → Embedding → Suche → Schätzung) funktioniert,
liefern aber **keine sinnvollen echten Geolokalisierungsergebnisse**, da sie
den tatsächlichen Orten visuell in keiner Weise ähneln.

## 3. Automatisierte Import-Skripte (empfohlen)

Statt Koordinaten manuell in `locations.json` einzutragen, stehen zwei
automatisierte Skripte zur Verfügung. Beide benötigen keine zusätzlichen
Python-Pakete (nur Standardbibliothek + die ohnehin installierte Pillow).

### 3.1 Eigene Fotos importieren (`scripts/import_photos.py`)

Liest GPS-Koordinaten automatisch aus EXIF-Metadaten oder aus
Google-Takeout-Begleitdateien aus, kopiert die Bilder und befüllt
`locations.json` - **ohne manuelle Koordinateneingabe**.

**Direkt von Kamera/Smartphone (EXIF):**
```bash
cd backend
python -m scripts.import_photos --source-dir "C:\Pfad\zu\Fotos" --dry-run   # Vorschau
python -m scripts.import_photos --source-dir "C:\Pfad\zu\Fotos"             # tatsächlicher Import
```

**Über Google Fotos (Google Takeout):**

Ein direkter, automatisierter API-Zugriff auf deine bestehende
Google-Fotos-Bibliothek ist seit einer Google-Richtlinienänderung vom
31. März 2025 nicht mehr möglich (die Google Photos Library API erlaubt
seither nur noch Zugriff auf von der jeweiligen App selbst hochgeladene
Inhalte - siehe
[Google-Ankündigung](https://developers.googleblog.com/en/google-photos-picker-api-launch-and-library-api-updates/)).
Der zuverlässige Weg ist der offizielle **Google-Takeout-Export**:

1. `https://takeout.google.com` öffnen, anmelden.
2. "Alle deaktivieren" klicken, dann nur **"Google Fotos"** aktivieren.
3. "Nächster Schritt" → Exportart ".zip" → "Export erstellen".
4. Nach Fertigstellung (E-Mail-Benachrichtigung) ZIP(s) herunterladen und entpacken.
5. Import-Skript darauf anwenden (`--recursive`, da Takeout
   Unterordner pro Jahr/Album anlegt):
   ```bash
   python -m scripts.import_photos --source-dir "C:\Pfad\Takeout\Google Fotos" --recursive
   ```
   Das Skript liest dabei automatisch die von Google mitgelieferten
   `*.supplemental-metadata.json`-Begleitdateien aus, die die
   Koordinaten auch dann enthalten, wenn Google sie aus der Bilddatei
   selbst entfernt hat.

**Mit automatischer Orts-/Stadt-/Land-Erkennung** (optional, über
OpenStreetMap Nominatim, benötigt Internet):
```bash
python -m scripts.import_photos --source-dir "C:\Pfad\zu\Fotos" --reverse-geocode
```

**Wichtiger Hinweis:** Über Messenger-Apps (WhatsApp, Telegram,
Instagram etc.) verschickte Fotos haben ihre EXIF-Daten in aller Regel
bereits verloren. Verwende Originaldateien oder Google-Takeout-Exporte.

### 3.2 Wikimedia Commons importieren (`scripts/import_wikimedia.py`)

Sucht und lädt automatisch **georeferenzierte Bilder mit eindeutig
freier Lizenz** (CC0, Public Domain, CC-BY, CC-BY-SA) über die
offizielle Wikimedia-Commons-API herunter - inklusive automatischer
Lizenz- und Autorenerfassung für korrekte Namensnennung. Bilder mit
unklarer oder eingeschränkter Lizenz (z.B. "Non-Commercial",
"No-Derivatives") werden automatisch übersprungen.

**Geosuche** (Bilder rund um einen Punkt, z.B. eine Sehenswürdigkeit):
```bash
python -m scripts.import_wikimedia --lat 48.1374 --lon 11.5755 --radius 2000 --dry-run
python -m scripts.import_wikimedia --lat 48.1374 --lon 11.5755 --radius 2000 --limit 30
```

**Kategoriesuche:**
```bash
python -m scripts.import_wikimedia --category "Category:Eiffel_Tower" --limit 20
```

Nach jedem Import (egal ob eigene Fotos oder Wikimedia Commons):
```bash
python -m scripts.seed_database
```

**Hinweis zur Nutzung:** Beide Skripte verwenden ausschließlich die
offiziellen, öffentlichen APIs (kein Web-Scraping), senden einen
aussagekräftigen User-Agent und halten die jeweiligen
Nutzungsrichtlinien ein (Nominatim: max. 1 Anfrage/Sekunde; Wikimedia:
angemessene, nicht-automatisierte Massennutzung). Für sehr große
Datenmengen (mehrere tausend Bilder) empfiehlt sich Rücksprache mit den
jeweiligen Nutzungsrichtlinien bzw. eine selbst gehostete
Nominatim-Instanz.

### 3.3 Manuelle Eingabe (Alternative)

Für einzelne, gezielt ausgewählte Bilder kann `locations.json` weiterhin
auch von Hand im Format
```json
{
  "filename": "mein_bild.jpg",
  "storage_path": "mein_bild.jpg",
  "latitude": 48.1374,
  "longitude": 11.5755,
  "location_name": "Marienplatz",
  "city": "München",
  "country": "Deutschland",
  "source": "eigene Aufnahme",
  "license": "CC-BY-4.0"
}
```
ergänzt werden.

## 4. Größenordnung: Wieviele Bilder werden benötigt?

Für einen Prototyp/Testbetrieb reichen bereits einige hundert Bilder pro
interessierender Region. Für belastbare, produktionsreife
Geolokalisierung sind – abhängig vom Anwendungsfall – üblicherweise
mehrere tausend bis zehntausende Referenzbilder pro Region sinnvoll, mit
möglichst diverser Perspektiven- und Tageszeitabdeckung.

Die NumPy-Fallback-Implementierung der Vektorsuche ist für bis zu
niedrige zehntausende Bilder performant genug für einen interaktiven
Prototyp. Für größere Datensätze wird dringend empfohlen, sicherzustellen,
dass FAISS erfolgreich installiert wurde (`VECTOR_BACKEND=faiss` bzw.
`auto` mit erfolgreicher FAISS-Installation).

## 5. Ausblick: Eigenes Modelltraining (spätere Phase)

Für Phase 1 bewusst NICHT umgesetzt, aber als Ausblick dokumentiert:

- **Fine-Tuning von DINOv2** auf domänenspezifische Daten (z.B.
  Architekturstile bestimmter Regionen) könnte die
  Unterscheidungsfähigkeit des Embeddings für Geolokalisierungszwecke
  verbessern (kontrastives Lernen mit geografisch gelabelten
  Bildpaaren/-triples).
- **Multi-Modell-Ensembles:** Kombination von DINOv2-Embeddings mit
  weiteren Signalen (z.B. CLIP für textuelle Konzepte, OCR-erkannte
  Ortsnamen/Schilder, erkannte Objekte via YOLO/GroundingDINO) für eine
  robustere Schätzung.
- **Klassifikationsbasierte Ansätze** (ähnlich PlaNet/GeoEstimation):
  Aufteilung der Erdoberfläche in geografische Zellen und Training eines
  Klassifikators statt reiner Ähnlichkeitssuche.

Diese Erweiterungen setzen einen deutlich größeren, sorgfältig
kuratierten Trainingsdatensatz sowie GPU-Trainingsinfrastruktur voraus und
sind bewusst außerhalb des Umfangs von Phase 1.
