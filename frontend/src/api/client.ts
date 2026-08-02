import axios, { AxiosError } from "axios";
import type { LocateResponse } from "../types";

// VITE_API_BASE_URL ist eine Build-Zeit-Variable (siehe frontend/.env.example
// bzw. docker-compose.yml build.args). Änderungen erfordern einen Neubau
// des Frontend-Images (siehe docs/Troubleshooting.md).
const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60_000, // Modell-Inferenz kann insbesondere auf CPU einige Sekunden dauern
});

/**
 * Lädt ein Bild hoch und ruft die Standortschätzung vom Backend ab.
 *
 * @param file Das hochzuladende Bild (JPEG/PNG/WEBP)
 * @param topK Anzahl der gewünschten ähnlichsten Treffer (1-20)
 */
export async function locateImage(file: File, topK: number = 5): Promise<LocateResponse> {
  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await apiClient.post<LocateResponse>("/api/v1/locate", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      params: { top_k: topK },
    });
    return response.data;
  } catch (error) {
    const axiosError = error as AxiosError<{ detail?: string }>;
    const message =
      axiosError.response?.data?.detail ?? axiosError.message ?? "Unbekannter Fehler bei der Standortschätzung.";
    throw new Error(message);
  }
}

/** Wandelt einen relativen /media/...-Pfad des Backends in eine absolute URL um. */
export function resolveMediaUrl(path: string): string {
  if (path.startsWith("http")) return path;
  return `${API_BASE_URL}${path}`;
}
