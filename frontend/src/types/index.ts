/**
 * TypeScript-Typen, die die Pydantic-Schemas des Backends spiegeln
 * (siehe backend/app/schemas/geo_image.py).
 *
 * Hinweis: Diese Typen werden manuell synchron zum Backend gehalten. Für
 * eine spätere Phase wäre eine automatische Generierung aus der
 * OpenAPI-Spezifikation (z.B. mittels "openapi-typescript") eine sinnvolle
 * Verbesserung, um Inkonsistenzen zwischen Backend und Frontend
 * auszuschließen (siehe docs/Architecture.md, Verbesserungsvorschläge).
 */

export interface MatchResult {
  id: number;
  filename: string;
  image_url: string;
  latitude: number;
  longitude: number;
  location_name: string | null;
  city: string | null;
  country: string | null;
  similarity: number;
  source: string | null;
  license: string | null;
}

export type ConfidenceLabel = "hoch" | "mittel" | "niedrig";

export interface LocationEstimate {
  latitude: number;
  longitude: number;
  confidence: number;
  confidence_label: ConfidenceLabel;
  radius_km: number;
  reasoning: string;
  supporting_matches: number;
}

export interface LocateResponse {
  matches: MatchResult[];
  location_estimate: LocationEstimate;
  processing_time_ms: number;
}

export interface ApiErrorResponse {
  detail: string;
}
