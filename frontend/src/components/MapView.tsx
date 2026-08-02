import { Circle, MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import type { LocationEstimate, MatchResult } from "../types";

// Standard-Marker-Icon-Fix: react-leaflet findet die Icon-Bilder unter Vite
// standardmäßig nicht automatisch, da Leaflet Pfade relativ zum CSS erwartet.
// Diese Workaround-Konfiguration importiert die Icons explizit als Assets.
import markerIcon2x from "leaflet/dist/images/marker-icon-2x.png";
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";

L.Icon.Default.mergeOptions({
  iconRetinaUrl: markerIcon2x,
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
});

interface MapViewProps {
  matches: MatchResult[];
  estimate: LocationEstimate;
}

/** Zeigt die geschätzte Position sowie alle Ähnlichkeitstreffer auf einer
 * interaktiven OpenStreetMap-Karte an. */
export function MapView({ matches, estimate }: MapViewProps) {
  return (
    <MapContainer
      center={[estimate.latitude, estimate.longitude]}
      zoom={4}
      scrollWheelZoom={true}
      className="map-view"
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>-Mitwirkende'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />

      <Circle
        center={[estimate.latitude, estimate.longitude]}
        radius={Math.max(estimate.radius_km, 1) * 1000}
        pathOptions={{ color: "#1976d2", fillOpacity: 0.1 }}
      />

      <Marker position={[estimate.latitude, estimate.longitude]}>
        <Popup>Geschätzter Standort</Popup>
      </Marker>

      {matches.map((match) => (
        <Marker key={match.id} position={[match.latitude, match.longitude]}>
          <Popup>
            {match.location_name} <br />
            Ähnlichkeit: {(match.similarity * 100).toFixed(1)}%
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}
