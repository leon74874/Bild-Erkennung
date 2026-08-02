import type { LocateResponse } from "../types";
import { LocationEstimateCard } from "./LocationEstimateCard";
import { MapView } from "./MapView";
import { MatchCard } from "./MatchCard";

interface ResultsPanelProps {
  result: LocateResponse;
}

/** Bündelt alle Ergebnis-Komponenten: Standortschätzung, Karte und
 * Liste der ähnlichsten Referenzbilder. */
export function ResultsPanel({ result }: ResultsPanelProps) {
  return (
    <div className="results-panel">
      <LocationEstimateCard estimate={result.location_estimate} />

      <MapView matches={result.matches} estimate={result.location_estimate} />

      <h3>Ähnlichste Referenzbilder</h3>
      <div className="results-panel__matches">
        {result.matches.map((match, index) => (
          <MatchCard key={match.id} match={match} rank={index + 1} />
        ))}
      </div>

      <p className="results-panel__timing">Verarbeitungszeit: {result.processing_time_ms.toFixed(0)} ms</p>
    </div>
  );
}
