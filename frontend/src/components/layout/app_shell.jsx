import { ArrowLeft, Map, Mic, ScanLine, WifiOff } from "lucide-react";
import { useEffect, useRef } from "react";
import LocationStatusChip from "./location_status_chip.jsx";
import "./app_shell.css";

export default function AppShell({
  children,
  onHome,
  onMap,
  onSpeak,
  onScan,
  currentLocation = null,
  activeAction = null,
  showHeader = true,
  showBottomActions = true,
  isHome = false,
  screenKey = "screen",
  isOnline = true,
}) {
  const mainRef = useRef(null);

  useEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: "auto" });

    const frame = window.requestAnimationFrame(() => {
      mainRef.current?.focus({ preventScroll: true });
    });

    return () => window.cancelAnimationFrame(frame);
  }, [screenKey]);

  return (
    <div className="mobile-app-shell">
      {showHeader && (
        <header className="mobile-app-header">
          <button className="gem-home-button" type="button" onClick={onHome}>
            <span className="gem-mark" aria-hidden="true">
              GEM
            </span>
            {!isHome && (
              <span className="gem-home-cue" aria-hidden="true">
                <ArrowLeft />
                <span>Home</span>
              </span>
            )}
            <span className="sr-only">Return to home</span>
          </button>

          <LocationStatusChip currentLocation={currentLocation} />
        </header>
      )}

      {!isOnline && (
        <div className="network-status-banner" role="status" aria-live="polite">
          <WifiOff aria-hidden="true" />
          <span>
            You are offline. Reconnect before loading QR information or routes.
          </span>
        </div>
      )}

      <main
        ref={mainRef}
        id="main-content"
        tabIndex={-1}
        className={`mobile-app-content ${
          showBottomActions ? "mobile-app-content--with-actions" : ""
        }`.trim()}
      >
        {children}
      </main>

      {showBottomActions && (
        <nav className="bottom-action-bar" aria-label="Main actions">
          <button
            type="button"
            className={`bottom-action ${activeAction === "map" ? "is-active" : ""}`}
            onClick={onMap}
            aria-current={activeAction === "map" ? "page" : undefined}
            aria-label="Open museum map"
          >
            <Map aria-hidden="true" />
            <span>Map</span>
          </button>

          <button
            type="button"
            className="speak-action"
            onClick={onSpeak}
            aria-label="Start a voice request"
          >
            <span className="speak-action-icon">
              <Mic aria-hidden="true" />
            </span>
            <span>Tap to Speak</span>
          </button>

          <button
            type="button"
            className={`bottom-action ${activeAction === "scan" ? "is-active" : ""}`}
            onClick={onScan}
            aria-current={activeAction === "scan" ? "page" : undefined}
            aria-label="Scan an item QR code"
          >
            <ScanLine aria-hidden="true" />
            <span>Scan</span>
          </button>
        </nav>
      )}
    </div>
  );
}
