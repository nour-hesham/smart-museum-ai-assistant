import { MapPin } from "lucide-react";

export default function LocationStatusChip({ currentLocation }) {
  const isEnabled = Boolean(currentLocation);
  const label = currentLocation?.label ?? "Off";

  return (
    <div
      className={`header-location-chip ${
        isEnabled ? "header-location-chip--on" : "header-location-chip--off"
      }`}
      aria-label={
        isEnabled
          ? `Current location: ${label}`
          : "Current location is not set"
      }
      title={isEnabled ? `Current location: ${label}` : "Current location off"}
    >
      <MapPin aria-hidden="true" />
      <span className="header-location-dot" aria-hidden="true" />
      <span className="header-location-copy">
        <span>Current location</span>
        <strong>{label}</strong>
      </span>
    </div>
  );
}
