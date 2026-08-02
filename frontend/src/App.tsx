import { useState } from "react";
import "./App.css";
import { locateImage } from "./api/client";
import { ImageUploader } from "./components/ImageUploader";
import { ResultsPanel } from "./components/ResultsPanel";
import type { LocateResponse } from "./types";

function App() {
  const [result, setResult] = useState<LocateResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleImageSelected(file: File) {
    setIsLoading(true);
    setError(null);
    setResult(null);
    try {
      const response = await locateImage(file, 5);
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unbekannter Fehler.");
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="app">
      <header className="app__header">
        <h1>GeoTrace</h1>
        <p>Open-Source-Prototyp zur bildbasierten Standortschätzung</p>
      </header>

      <main className="app__main">
        <ImageUploader onImageSelected={handleImageSelected} isLoading={isLoading} />

        {error && (
          <div className="app__error" role="alert">
            {error}
          </div>
        )}

        {result && <ResultsPanel result={result} />}
      </main>

      <footer className="app__footer">
        <p>
          GeoTrace ist ein Forschungs-/Bildungsprojekt (Phase 1). Standortschätzungen basieren ausschließlich auf
          visueller Ähnlichkeit zu Referenzbildern und stellen keine verifizierte, forensische Ortsbestimmung dar.
        </p>
      </footer>
    </div>
  );
}

export default App;
