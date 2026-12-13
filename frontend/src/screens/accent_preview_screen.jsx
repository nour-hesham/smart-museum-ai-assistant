import {
  BookOpenText,
  CircleHelp,
  Map,
  MapPinned,
  Mic2,
  Route,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { formatResolutionMethod } from "../contracts/api_contracts.js";
import "./accent_preview_screen.css";

const INTENT_META = {
  information: {
    label: "Information",
    action: "Get Information",
    icon: BookOpenText,
  },
  directions: {
    label: "Directions",
    action: "Show Route",
    icon: Route,
  },
  map: {
    label: "Map",
    action: "Show Map",
    icon: Map,
  },
  map_only: {
    label: "Map",
    action: "Show Map",
    icon: Map,
  },
};

function formatConfidence(value) {
  if (value == null || Number.isNaN(Number(value))) return "Not available";
  return `${Math.round(Number(value) * 100)}%`;
}

export default function AccentPreviewScreen({
  preview,
  currentLocation,
  onSpeakAgain,
  onContinue,
}) {
  const intentName = preview.intent?.name || "unknown";
  const intentMeta = INTENT_META[intentName] || {
    label: "Needs review",
    action: "Continue",
    icon: Sparkles,
  };
  const PrimaryIcon = intentMeta.icon;
  const accentPercent = preview.accent_confidence == null
    ? 0
    : Math.round(preview.accent_confidence * 100);
  const needsClarification = Boolean(preview.needs_clarification);
  const transcriptClarification =
    needsClarification && preview.clarification_type === "transcript";
  const intentClarification =
    needsClarification && preview.clarification_type === "intent";
  const needsLocation =
    !needsClarification && intentName === "directions" && !currentLocation;
  const primaryLabel = transcriptClarification
    ? "Speak Again"
    : needsClarification
      ? "Clarify Request"
      : needsLocation
        ? "Scan Current Location"
        : intentMeta.action;
  const PrimaryActionIcon = transcriptClarification
    ? RotateCcw
    : needsClarification
      ? CircleHelp
      : needsLocation
        ? MapPinned
        : PrimaryIcon;

  return (
    <section className="accent-preview-screen">
      <div className="accent-preview-heading">
        <p className="screen-kicker">Academic preview</p>
        <h1>Review your request</h1>
        <p>Check what the accent-aware assistant understood before continuing.</p>
      </div>

      <article className="transcript-card">
        <div className="transcript-card-label">
          <Mic2 aria-hidden="true" />
          We heard
        </div>
        <blockquote>“{preview.transcript}”</blockquote>
        {preview.transcript_normalized && (
          <small className="transcript-normalization-note">
            Museum names were normalized from the speech transcript. The original audio was not changed.
          </small>
        )}
      </article>

      <section className="accent-summary-card" aria-label="Accent result">
        <div className="accent-summary-title">
          <div>
            <span>Predicted accent</span>
            <strong>{preview.accent_label}</strong>
          </div>
          <b>{formatConfidence(preview.accent_confidence)}</b>
        </div>
        <div className="confidence-track" aria-hidden="true">
          <span style={{ width: `${accentPercent}%` }} />
        </div>
        <div className="model-line">
          <span>ASR model</span>
          <strong>{preview.model_used}</strong>
        </div>
        <div className="model-line">
          <span>Accent classifier</span>
          <strong>{preview.classifier_model_used}</strong>
        </div>
      </section>

      <section className="understanding-grid" aria-label="Request understanding">
        <article>
          <span>Request type</span>
          <strong>{intentClarification ? "Needs clarification" : intentMeta.label}</strong>
          {preview.intent?.confidence != null && (
            <small>{formatConfidence(preview.intent.confidence)} confidence</small>
          )}
        </article>
        <article>
          <span>{intentName === "directions" ? "Destination" : "Museum item"}</span>
          <strong>
            {preview.entity?.label ||
              (["map", "map_only"].includes(intentName)
                ? "Not required"
                : transcriptClarification
                  ? "Not confidently recognized"
                  : "Needs clarification")}
          </strong>
          {preview.entity?.resolution_method && (
            <small>{formatResolutionMethod(preview.entity.resolution_method)}</small>
          )}
        </article>
      </section>

      {needsClarification && (
        <div className="preview-clarification-note" role="note">
          <CircleHelp aria-hidden="true" />
          <div>
            <strong>{transcriptClarification ? "Please say it again." : "One choice is needed."}</strong>
            <span>
              {preview.clarification_message ||
                "Choose the intended action or museum item before continuing."}
            </span>
          </div>
        </div>
      )}

      {intentName === "information" &&
        ["current_location_context", "current location context"].includes(
          preview.entity?.resolution_method,
        ) && (
          <div className="preview-context-note" role="note">
            No item name was spoken, so the current museum location was used.
          </div>
        )}

      {intentName === "information" &&
        ["content_context", "content context"].includes(
          preview.entity?.resolution_method,
        ) && (
          <div className="preview-context-note" role="note">
            No item name was spoken, so the last information item you viewed was used.
          </div>
        )}

      {needsLocation && (
        <div className="preview-location-note">
          <MapPinned aria-hidden="true" />
          <div>
            <strong>Your destination is ready.</strong>
            <span>Scan a nearby museum QR to set the route starting point.</span>
          </div>
        </div>
      )}

      <div className="accent-preview-actions">
        {!transcriptClarification && (
          <button type="button" className="secondary-action" onClick={onSpeakAgain}>
            <RotateCcw aria-hidden="true" />
            Speak Again
          </button>
        )}
        <button type="button" className="primary-action" onClick={onContinue}>
          <PrimaryActionIcon aria-hidden="true" />
          {primaryLabel}
        </button>
      </div>
    </section>
  );
}
