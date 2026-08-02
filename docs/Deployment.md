# Deployment.md – Produktivbetrieb

Dieses Dokument beschreibt, wie GeoTrace über die lokale
Entwicklungsumgebung hinaus betrieben werden kann, sowie die
Konfigurationsoptionen und Empfehlungen für einen produktionsnäheren
Einsatz.

## 1. Lokaler Betrieb (Standardfall für Phase 1)

```bash
cp .env.example .env
docker compose up --build -d
```

Der Zusatz `-d` startet die Container im Hintergrund ("detached"). Logs
können weiterhin eingesehen werden mit:
```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f db
```

## 2. Konfiguration über Umgebungsvariablen

Alle relevanten Einstellungen werden über Umgebungsvariablen gesteuert
(siehe `.env.example` im Root sowie `backend/.env.example`). Wichtige
produktionsrelevante Variablen:

| Variable | Beschreibung | Produktionsempfehlung |
|---|---|---|
| `POSTGRES_PASSWORD` | Datenbank-Passwort | Starkes, zufälliges Passwort statt Standardwert |
| `CORS_ORIGINS` | Erlaubte Frontend-Origins | Exakt auf die tatsächliche Domain beschränken, keine Wildcards |
| `RATE_LIMIT_LOCATE` | Rate-Limit des `/locate`-Endpunkts | An erwartete Last anpassen |
| `EMBEDDING_DEVICE` | `cpu` oder `cuda` | `cuda` bei verfügbarer GPU für deutlich bessere Latenz |
| `LOG_LEVEL` | Logging-Detailgrad | `INFO` oder `WARNING` in Produktion (nicht `DEBUG`) |
| `VITE_API_BASE_URL` | Backend-URL fürs Frontend (Build-Zeit!) | Öffentliche HTTPS-URL des Backends |

## 3. HTTPS / Reverse Proxy

Docker Compose in diesem Projekt liefert HTTP ohne TLS aus. Für einen
öffentlich erreichbaren Betrieb wird dringend empfohlen, einen
Reverse Proxy mit TLS-Terminierung vorzuschalten, z.B.:

- **Traefik** oder **nginx** als zusätzlicher Compose-Service mit
  Let's-Encrypt-Integration (z.B. über `certbot` oder Traefiks
  eingebauten ACME-Support).
- Cloud-Provider-eigene Load Balancer mit TLS (z.B. AWS ALB, GCP Load
  Balancer), falls in einer Cloud-Umgebung betrieben.

Dies ist bewusst nicht Teil von Phase 1, da es stark von der konkreten
Zielinfrastruktur (eigener Server, Cloud-Anbieter, Domain) abhängt und
daher manuell konfiguriert werden muss. Grober Ablauf für eine
Selbst-Hosting-Lösung mit Traefik:

1. Domain registrieren und DNS-A-Record auf die Server-IP zeigen lassen.
2. Traefik als zusätzlichen Service in `docker-compose.yml` ergänzen,
   mit `labels:` an den Services `backend` und `frontend`, die Traefik
   mitteilen, unter welcher Subdomain sie erreichbar sein sollen.
3. Traefik mit einem ACME-Resolver für automatische Let's-Encrypt-Zertifikate
   konfigurieren.
4. `CORS_ORIGINS` und `VITE_API_BASE_URL` auf die finalen HTTPS-Domains
   anpassen und neu bauen.

## 4. Skalierung

Für höhere Last kommen folgende Maßnahmen in Betracht:

- **Mehrere Backend-Replicas:** `docker compose up --scale backend=3`. 
  **Wichtig:** Dazu muss zwingend ein gemeinsamer Rate-Limit-Speicher
  (Redis) konfiguriert werden (siehe unten), da der aktuelle In-Memory-
  Rate-Limiter sonst pro Replica unabhängig zählt.
- **Redis für verteiltes Rate-Limiting:**
  ```yaml
  redis:
    image: redis:7-alpine
  ```
  und in `app/core/rate_limiter.py`:
  ```python
  limiter = Limiter(key_func=get_remote_address, storage_uri="redis://redis:6379")
  ```
- **GPU-Instanzen** für die Embedding-Berechnung bei hohem Anfragevolumen
  (siehe `docs/Installation.md`, Abschnitt 11).
- **Read-Replicas der PostgreSQL-Datenbank** bei sehr hohem Leseaufkommen
  (für Phase 1 typischerweise nicht nötig).

## 5. Backup

Wichtigste zu sichernde Daten:

1. **PostgreSQL-Datenbank** (Docker-Volume `geotrace_db_data`):
   ```bash
   docker compose exec db pg_dump -U geotrace geotrace > backup_$(date +%Y%m%d).sql
   ```
   Wiederherstellung:
   ```bash
   cat backup_20260101.sql | docker compose exec -T db psql -U geotrace geotrace
   ```
2. **Referenzbilder + Vektorindex** (Docker-Volume `geotrace_data`):
   ```bash
   docker run --rm -v geotrace_data:/data -v $(pwd):/backup alpine \
     tar czf /backup/geotrace_data_backup.tar.gz -C /data .
   ```

## 6. Monitoring

Für Phase 1 steht der `/health`-Endpunkt zur Verfügung, der sich in
gängige Monitoring-Systeme einbinden lässt:

- **Uptime-Checks:** Jeder HTTP-Monitoring-Dienst (z.B. UptimeRobot,
  Healthchecks.io) kann periodisch `GET /health` abfragen und bei
  Status ≠ 200 bzw. `"status": "degraded"` alarmieren.
- **Log-Aggregation:** Die rotierenden Logdateien unter `backend/logs/`
  (bzw. im Docker-Volume `geotrace_logs`) können mit Tools wie Loki,
  ELK/Elastic Stack oder einer einfachen `docker compose logs`-Pipeline
  weiterverarbeitet werden.
- **Metriken (Ausblick, nicht in Phase 1 enthalten):** Eine
  Prometheus-`/metrics`-Instrumentierung (z.B. via
  `prometheus-fastapi-instrumentator`) wäre eine sinnvolle Erweiterung
  für detaillierte Latenz-/Durchsatzmetriken.

## 7. Produktions-Checkliste

Vor einem öffentlichen Produktivbetrieb sollten mindestens folgende Punkte
zusätzlich zu Phase 1 umgesetzt werden:

- [ ] Starke, individuelle Datenbank-Passwörter (nicht die Standardwerte
      aus `.env.example`)
- [ ] TLS/HTTPS über Reverse Proxy
- [ ] `CORS_ORIGINS` exakt auf die Produktions-Domain beschränkt
- [ ] Authentifizierung/Autorisierung für die API (in Phase 1 nicht
      enthalten)
- [ ] Redis-basiertes, verteiltes Rate-Limiting bei Mehrfach-Instanzen
- [ ] Regelmäßige automatisierte Backups (siehe Abschnitt 5)
- [ ] Monitoring/Alerting eingerichtet
- [ ] Lizenzprüfung aller im Datensatz verwendeten Bilder abgeschlossen
- [ ] Datenschutzhinweise für Nutzer (Bild-Uploads, Verarbeitungszweck)
      ergänzt, falls personenbezogene/sensible Aufnahmen möglich sind
