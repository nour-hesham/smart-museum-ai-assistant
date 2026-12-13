import {
  ChevronDown,
  Flag,
  MapPin,
  Navigation,
  ScanLine,
} from "lucide-react";
import MuseumMap from "../components/map/museum_map.jsx";
import "./map_screen.css";

export default function MapScreen({
  mode = "overview",
  currentLocation,
  route = null,
  onScanLocation,
}) {
  const isRouteMode = mode === "route" && route;

  return (
    <section className={`map-overview-screen ${isRouteMode ? "map-route-screen" : ""}`}>
      {isRouteMode ? (
        <div className="route-result-heading">
          <div className="route-result-icon" aria-hidden="true">
            <Navigation />
          </div>
          <div>
            <p className="screen-kicker">Directions ready</p>
            <h1>{route.to_label}</h1>
            <p>
              From <strong>{route.from_label}</strong>
            </p>
          </div>
        </div>
      ) : (
        <div className="map-overview-heading">
          <p className="screen-kicker">Museum map</p>
          <h1>Explore the GEM</h1>
        </div>
      )}

      <MuseumMap
        currentNode={currentLocation}
        route={isRouteMode ? route : null}
        compact
      />

      {isRouteMode ? (
        <div className="route-result-panel">
          <div className="route-result-summary">
            <div className="route-result-point route-result-point--start">
              <MapPin aria-hidden="true" />
              <div>
                <span>Start</span>
                <strong>{route.from_label}</strong>
              </div>
            </div>
            <div className="route-result-divider" aria-hidden="true" />
            <div className="route-result-point route-result-point--destination">
              <Flag aria-hidden="true" />
              <div>
                <span>Destination</span>
                <strong>{route.to_label}</strong>
              </div>
            </div>
          </div>

          <details className="route-instructions">
            <summary>
              <span>
                <Navigation aria-hidden="true" />
                View route instructions
              </span>
              <ChevronDown aria-hidden="true" />
            </summary>
            <p>{route.instructions_text}</p>
          </details>

          <button
            type="button"
            className="route-change-location"
            onClick={onScanLocation}
          >
            <ScanLine aria-hidden="true" />
            Change starting location
          </button>
        </div>
      ) : (
        <div
          className={`map-location-action ${
            currentLocation ? "map-location-action--on" : "map-location-action--off"
          }`}
        >
          <div className="map-location-message">
            <MapPin aria-hidden="true" />
            <div>
              <strong>
                {currentLocation
                  ? `Using ${currentLocation.label} as your location`
                  : "Scan a QR code to enable location"}
              </strong>
              <span>
                {currentLocation
                  ? "This location will be used for directions."
                  : "Location is needed to show your pin and build routes."}
              </span>
            </div>
          </div>

          <button type="button" onClick={onScanLocation}>
            <ScanLine aria-hidden="true" />
            {currentLocation ? "Change" : "Scan"}
          </button>
        </div>
      )}
    </section>
  );
}
