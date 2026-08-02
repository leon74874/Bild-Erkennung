# API.md – API-Referenz

Basis-URL (lokal): `http://localhost:8000`

Interaktive, automatisch generierte Dokumentation (Swagger UI):
`http://localhost:8000/docs`
Alternative Darstellung (ReDoc): `http://localhost:8000/redoc`

Alle Antworten sind `application/json`, sofern nicht anders angegeben.

---

## Inhaltsverzeichnis

- [GET /](#get-)
- [GET /health](#get-health)
- [POST /api/v1/locate](#post-apiv1locate)
- [GET /media/{filename}](#get-mediafilename)
- [Fehlerformat](#fehlerformat)
- [Rate-Limiting](#rate-limiting)

---

## `GET /`

Einfacher Root-Endpunkt mit grundlegenden API-Informationen. Nützlich für
einen schnellen manuellen Erreichbarkeitstest.

**Beispiel-Request:**
```bash
curl http://localhost:8000/
```

**Beispiel-Response (200 OK):**
```json
{
  "name": "GeoTrace API",
  "version": "0.1.0",
  "docs": "/docs",
  "health": "/health"
}
```

---

## `GET /health`

Prüft die Erreichbarkeit von Datenbank und Vektorindex. Wird auch vom
Docker-`HEALTHCHECK` verwendet. Lädt bewusst **nicht** das ML-Modell, damit
der Endpunkt auch während eines laufenden Modell-Downloads sofort antwortet.

**Beispiel-Request:**
```bash
curl http://localhost:8000/health
```

**Beispiel-Response (200 OK):**
```json
{
  "status": "ok",
  "database": "ok",
  "vector_index_size": 12,
  "embedding_model": "facebook/dinov2-base"
}
```

| Feld | Typ | Beschreibung |
|---|---|---|
| `status` | string | `"ok"` oder `"degraded"` |
| `database` | string | `"ok"` oder `"error"` |
| `vector_index_size` | integer | Anzahl der im Vektorindex gespeicherten Bilder |
| `embedding_model` | string | Konfigurierter Modellname (HuggingFace-ID) |

---

## `POST /api/v1/locate`

Der zentrale Endpunkt: nimmt ein Bild entgegen und liefert die ähnlichsten
Referenzbilder sowie eine Standortschätzung zurück.

**Content-Type:** `multipart/form-data`

**Query-Parameter:**

| Parameter | Typ | Pflicht | Standard | Beschreibung |
|---|---|---|---|---|
| `top_k` | integer | nein | `5` | Anzahl der zurückzugebenden Treffer (1–20) |

**Form-Felder:**

| Feld | Typ | Pflicht | Beschreibung |
|---|---|---|---|
| `file` | Datei | ja | Bilddatei (JPEG, PNG oder WEBP), max. 15 MB (konfigurierbar über `MAX_UPLOAD_SIZE_MB`) |

**Beispiel-Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/locate?top_k=5" \
  -F "file=@/pfad/zu/meinem_bild.jpg;type=image/jpeg"
```

**Beispiel-Response (200 OK):**
```json
{
  "matches": [
    {
      "id": 3,
      "filename": "demo_002_rom.jpg",
      "image_url": "/media/demo_002_rom.jpg",
      "latitude": 41.8902,
      "longitude": 12.4922,
      "location_name": "Kolosseum",
      "city": "Rom",
      "country": "Italien",
      "similarity": 0.8734,
      "source": "synthetic-demo-generator",
      "license": "Von GeoTrace generiert (technischer Platzhalter)"
    }
  ],
  "location_estimate": {
    "latitude": 41.8905,
    "longitude": 12.4919,
    "confidence": 0.81,
    "confidence_label": "hoch",
    "radius_km": 3.2,
    "reasoning": "Die Schätzung basiert auf den 5 ähnlichsten Bildern aus der Referenzdatenbank. Der beste Treffer ('Kolosseum') erreichte eine visuelle Ähnlichkeit von 87.3% ...",
    "supporting_matches": 5
  },
  "processing_time_ms": 342.17
}
```

**Antwortfelder – `matches[]` (`MatchResult`):**

| Feld | Typ | Beschreibung |
|---|---|---|
| `id` | integer | Datenbank-ID des Referenzbildes |
| `filename` | string | Ursprünglicher Dateiname |
| `image_url` | string | Relativer Pfad zum Bild (`/media/...`) |
| `latitude` / `longitude` | float | Koordinaten des Referenzbildes |
| `location_name` | string \| null | Ortsname |
| `city` / `country` | string \| null | Stadt / Land |
| `similarity` | float | Kosinus-Ähnlichkeit (-1 bis 1, höher = ähnlicher) |
| `source` | string \| null | Herkunft des Referenzbildes |
| `license` | string \| null | Lizenzinformation |

**Antwortfelder – `location_estimate` (`LocationEstimateOut`):**

| Feld | Typ | Beschreibung |
|---|---|---|
| `latitude` / `longitude` | float | Geschätzte Koordinaten |
| `confidence` | float | Konfidenzwert (0–1) |
| `confidence_label` | string | `"hoch"`, `"mittel"` oder `"niedrig"` |
| `radius_km` | float | Geografischer Streuradius der Treffer |
| `reasoning` | string | Textuelle, regelbasierte Begründung |
| `supporting_matches` | integer | Anzahl der zugrunde liegenden Treffer |

**Mögliche Fehlerantworten:**

| Status | Ursache |
|---|---|
| `400 Bad Request` | Ungültiges Bild (falscher Typ, leer, nicht dekodierbar, zu groß) |
| `404 Not Found` | Keine Treffer im Vektorindex gefunden |
| `422 Unprocessable Entity` | Ungültige Parameter (z.B. `top_k` außerhalb 1–20) |
| `429 Too Many Requests` | Rate-Limit überschritten |
| `503 Service Unavailable` | Vektorindex leer oder ML-Modell nicht ladbar |

---

## `GET /media/{filename}`

Statische Auslieferung der im Backend gespeicherten Referenzbilder (für
Thumbnail-Anzeige im Frontend). `filename` entspricht dem Wert von
`image_url` aus der `/locate`-Antwort (ohne führendes `/media/`).

**Beispiel:**
```
GET /media/demo_002_rom.jpg
```

---

## Fehlerformat

Alle Fehlerantworten folgen demselben, einfachen Schema:

```json
{
  "detail": "Menschlich lesbare Fehlerbeschreibung."
}
```

Bei Validierungsfehlern (`422`) liefert FastAPI zusätzlich ein detaillierteres,
feldweises Format (Standard-Pydantic-Validierungsfehler).

---

## Rate-Limiting

Der `/api/v1/locate`-Endpunkt ist standardmäßig auf **10 Anfragen pro Minute
pro Client-IP** begrenzt (konfigurierbar über die Umgebungsvariable
`RATE_LIMIT_LOCATE`, Syntax siehe
[slowapi-Dokumentation](https://slowapi.readthedocs.io)). Bei Überschreitung
wird `429 Too Many Requests` mit einer entsprechenden Fehlermeldung
zurückgegeben.

**Hinweis:** Der Rate-Limiter verwendet aktuell In-Memory-Speicherung und
ist daher nur pro Backend-Prozess wirksam (nicht Multi-Instanz-fähig ohne
zusätzliche Konfiguration eines gemeinsamen Speichers wie Redis – siehe
[`Deployment.md`](Deployment.md)).
