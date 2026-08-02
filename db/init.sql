-- =============================================================================
-- GeoTrace - Datenbankschema (PostgreSQL + PostGIS)
-- =============================================================================
-- Dieses Skript wird beim ersten Start des postgis/postgis-Docker-Containers
-- automatisch ausgeführt (siehe docker-compose.yml, Mount unter
-- /docker-entrypoint-initdb.d/). Es kann auch manuell ausgeführt werden:
--
--   psql -U geotrace -d geotrace -f db/init.sql
--
-- Architekturhinweis:
-- Die Bild-Embeddings selbst werden NICHT in dieser Tabelle gespeichert,
-- sondern in einem separaten Vektorindex (FAISS bzw. NumPy-Fallback,
-- siehe app/services/vector_index_service.py). Diese Tabelle enthält nur
-- die relationalen Metadaten (Koordinaten, Ortsname, Lizenzinformationen
-- etc.) sowie eine PostGIS-Geography-Spalte für zukünftige, native
-- räumliche Abfragen (z.B. "alle Referenzbilder im Umkreis von 50 km").
-- =============================================================================

-- PostGIS-Erweiterung aktivieren (idempotent)
CREATE EXTENSION IF NOT EXISTS postgis;

-- Haupttabelle für georeferenzierte Referenzbilder
CREATE TABLE IF NOT EXISTS geo_images (
    id              SERIAL PRIMARY KEY,
    faiss_id        INTEGER UNIQUE NOT NULL,       -- Verknüpfung zum Vektorindex
    filename        VARCHAR(255) NOT NULL,
    storage_path    VARCHAR(512) NOT NULL,
    latitude        DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude       DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    geom            GEOGRAPHY(POINT, 4326),        -- automatisch befüllt via Trigger
    location_name   VARCHAR(255),
    city            VARCHAR(255),
    country         VARCHAR(255),
    source          VARCHAR(255),
    license         VARCHAR(255),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Indizes für performante Lookups
CREATE INDEX IF NOT EXISTS idx_geo_images_faiss_id ON geo_images (faiss_id);
CREATE INDEX IF NOT EXISTS idx_geo_images_geom ON geo_images USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_geo_images_country ON geo_images (country);

-- Trigger-Funktion: berechnet die geography-Spalte automatisch aus
-- latitude/longitude bei INSERT oder UPDATE. So muss die Anwendung die
-- geom-Spalte nicht selbst pflegen, und sie bleibt garantiert konsistent.
CREATE OR REPLACE FUNCTION update_geo_images_geom() RETURNS TRIGGER AS $$
BEGIN
    NEW.geom := ST_SetSRID(ST_MakePoint(NEW.longitude, NEW.latitude), 4326)::geography;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_update_geom ON geo_images;
CREATE TRIGGER trg_update_geom
    BEFORE INSERT OR UPDATE OF latitude, longitude ON geo_images
    FOR EACH ROW
    EXECUTE FUNCTION update_geo_images_geom();

-- Beispiel für eine zukünftige räumliche Abfrage (Phase 2+), bereits durch
-- den GIST-Index auf 'geom' performant unterstützt:
--
--   SELECT id, location_name,
--          ST_Distance(geom, ST_SetSRID(ST_MakePoint(11.5755, 48.1374), 4326)::geography) / 1000 AS distance_km
--   FROM geo_images
--   WHERE ST_DWithin(geom, ST_SetSRID(ST_MakePoint(11.5755, 48.1374), 4326)::geography, 50000)
--   ORDER BY distance_km;
