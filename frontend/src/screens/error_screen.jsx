import { AlertTriangle, Home, RotateCcw } from "lucide-react";
import "./error_screen.css";

export default function ErrorScreen({
  title = "Something went wrong",
  message,
  retryLabel = "Try Again",
  onRetry,
  onHome,
}) {
  return (
    <section className="error-screen" role="alert" aria-live="assertive">
      <div className="error-screen-icon" aria-hidden="true">
        <AlertTriangle />
      </div>
      <p className="screen-kicker">Unable to continue</p>
      <h1>{title}</h1>
      <p>{message}</p>

      <div className="error-screen-actions">
        {onRetry && (
          <button type="button" className="primary-action" onClick={onRetry}>
            <RotateCcw aria-hidden="true" />
            {retryLabel}
          </button>
        )}
        <button type="button" className="secondary-action" onClick={onHome}>
          <Home aria-hidden="true" />
          Return Home
        </button>
      </div>
    </section>
  );
}
