import type { ConfidenceLabel, LocationEstimate } from "../types";

interface LocationEstimateCardProps {
  estimate: LocationEstimate;
}

const CONFIDENCE_COLORS: Record<ConfidenceLabel, string> = {
  hoch: "#2e7d32",
  mittel: "#f9a825",
  niedrig: "#c62828",
};

/** Zeigt die geschätzten Koordinaten, den Konfidenzwert und die
 * regelbasierte textuelle Begründung der Schätzung an. */
export function LocationEstimateCard({ estimate }: LocationEstimateCardProps) {
  const color = CONFIDENCE_COLORS[estimate.confidence_label];

  return (
    <div className="estimate-card">
      <h3>Geschätzter Standort</h3>
      <p className="estimate-card__coords">
        {estimate.latitude.toFixed(5)}, {estimate.longitude.toFixed(5)}
      </p>

      <div className="estimate-card__confidence">
        <span className="estimate-card__badge" style={{ backgroundColor: color }}>
          Vertrauen: {estimate.confidence_label} ({(estimate.confidence * 100).toFixed(0)}%)
        </span>
        <span className="estimate-card__radius">Streuradius: ~{estimate.radius_km.toFixed(1)} km</span>
      </div>

      <p className="estimate-card__reasoning">{estimate.reasoning}</p>
    </div>
  );
}
