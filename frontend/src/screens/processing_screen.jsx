import { LoaderCircle } from "lucide-react";
import "./processing_screen.css";

export default function ProcessingScreen({
  title = "Processing…",
  message = "Please wait a moment.",
}) {
  return (
    <section className="processing-screen" aria-live="polite" aria-busy="true">
      <div className="processing-spinner" aria-hidden="true">
        <LoaderCircle />
      </div>
      <p className="screen-kicker">GEM assistant</p>
      <h1>{title}</h1>
      <p>{message}</p>
    </section>
  );
}
