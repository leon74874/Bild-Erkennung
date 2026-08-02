import type { MatchResult } from "../types";
import { resolveMediaUrl } from "../api/client";

interface MatchCardProps {
  match: MatchResult;
  rank: number;
}

/** Zeigt ein einzelnes Referenzbild inklusive Metadaten und Ähnlichkeit an. */
export function MatchCard({ match, rank }: MatchCardProps) {
  return (
    <div className="match-card">
      <span className="match-card__rank">#{rank}</span>
      <img
        src={resolveMediaUrl(match.image_url)}
        alt={match.location_name ?? "Referenzbild"}
        className="match-card__thumbnail"
        loading="lazy"
      />
      <div className="match-card__info">
        <h4>{match.location_name ?? "Unbekannter Ort"}</h4>
        <p>
          {match.city ?? "?"}, {match.country ?? "?"}
        </p>
        <p className="match-card__similarity">Ähnlichkeit: {(match.similarity * 100).toFixed(1)}%</p>
        <p className="match-card__coords">
          {match.latitude.toFixed(4)}, {match.longitude.toFixed(4)}
        </p>
        {match.license && <p className="match-card__license">Lizenz: {match.license}</p>}
      </div>
    </div>
  );
}
