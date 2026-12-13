import {
  BookOpenText,
  Map,
  MapPin,
  Mic2,
  Route,
  ScanLine,
  SearchX,
} from "lucide-react";
import "./clarification_screen.css";

const INTENT_OPTIONS = {
  information: {
    label: "Information",
    description: "Tell me about the item",
    icon: BookOpenText,
  },
  directions: {
    label: "Directions",
    description: "Show me how to reach it",
    icon: Route,
  },
  map: {
    label: "Museum Map",
    description: "Open the full map",
    icon: Map,
  },
  map_only: {
    label: "Museum Map",
    description: "Open the full map",
    icon: Map,
  },
};

function uniqueIntentOptions(preview) {
  const intents = [preview?.intent, ...(preview?.intent_candidates || [])]
    .filter((intent) => intent?.name)
    .filter(
      (intent, index, items) =>
        items.findIndex((candidate) => candidate.name === intent.name) === index,
    );

  if (intents.length > 1) return intents;

  return [
    { name: "information" },
    { name: "directions" },
    { name: "map" },
  ];
}

export default function ClarificationScreen({
  preview,
  onSelectIntent,
  onSelectEntity,
  onScan,
  onSpeakAgain,
}) {
  const clarificationType = preview?.clarification_type || "entity";
  const isIntentClarification = clarificationType === "intent";
  const isTranscriptClarification = clarificationType === "transcript";
  const entityCandidates = preview?.entity_candidates || [];
  const intentCandidates = uniqueIntentOptions(preview);
  const intentName = preview?.intent?.name;
  const canScanItem =
    !isIntentClarification && !isTranscriptClarification && intentName === "information";

  const title = isTranscriptClarification
    ? "Please say the request again"
    : isIntentClarification
      ? "What would you like to do?"
      : intentName === "directions"
        ? "Which destination do you mean?"
        : "Which museum item do you mean?";

  const fallbackMessage = isTranscriptClarification
    ? "The transcript was not reliable enough to choose a museum action safely."
    : isIntentClarification
      ? "Choose one action so the assistant can continue safely."
      : "Choose one of the matching museum results, or say the name again.";

  return (
    <section className="clarification-screen">
      <div className="clarification-icon" aria-hidden="true">
        <SearchX />
      </div>

      <p className="screen-kicker">One detail is missing</p>
      <h1>{title}</h1>
      <p className="clarification-message">
        {preview?.clarification_message || fallbackMessage}
      </p>

      {preview?.transcript && (
        <article className="clarification-transcript">
          <span>We heard</span>
          <blockquote>“{preview.transcript}”</blockquote>
        </article>
      )}

      {isIntentClarification && !isTranscriptClarification && (
        <div className="clarification-choice-list" aria-label="Choose request type">
          {intentCandidates.map((intent) => {
            const meta = INTENT_OPTIONS[intent.name] || INTENT_OPTIONS.information;
            const IntentIcon = meta.icon;
            return (
              <button
                key={intent.name}
                type="button"
                className="clarification-choice"
                onClick={() => onSelectIntent(intent.name)}
              >
                <IntentIcon aria-hidden="true" />
                <span>
                  <strong>{meta.label}</strong>
                  <small>{meta.description}</small>
                </span>
              </button>
            );
          })}
        </div>
      )}

      {!isIntentClarification && !isTranscriptClarification && entityCandidates.length > 0 && (
        <div className="clarification-choice-list" aria-label="Choose museum result">
          {entityCandidates.map((entity) => (
            <button
              key={`${entity.node_key || entity.item_id}-${entity.label}`}
              type="button"
              className="clarification-choice"
              onClick={() => onSelectEntity(entity)}
            >
              <MapPin aria-hidden="true" />
              <span>
                <strong>{entity.label}</strong>
                <small>
                  {entity.entity_type === "facility"
                    ? "Visitor facility"
                    : entity.entity_type || "Museum item"}
                </small>
              </span>
            </button>
          ))}
        </div>
      )}

      <div className="clarification-actions">
        {canScanItem && (
          <button type="button" className="primary-action" onClick={onScan}>
            <ScanLine aria-hidden="true" />
            Scan an Item QR
          </button>
        )}
        <button type="button" className="secondary-action" onClick={onSpeakAgain}>
          <Mic2 aria-hidden="true" />
          Speak Again and Say It Clearly
        </button>
      </div>

      {canScanItem && (
        <p className="clarification-tip">
          You can scan an item for basic information, then ask “Tell me more about this.”
        </p>
      )}
    </section>
  );
}
