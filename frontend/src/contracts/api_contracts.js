/**
 * Stable frontend/backend integration boundary.
 *
 * The UI depends on the normalized response shapes documented in
 * the FastAPI routes and Pydantic schemas, not on the internal ML or database code.
 */
export const API_ENDPOINTS = Object.freeze({
  health: "/api/health",
  readiness: "/api/readiness",
  item: (itemId) => `/api/items/${encodeURIComponent(itemId)}`,
  itemMapNode: (itemId) =>
    `/api/items/${encodeURIComponent(itemId)}/map-node`,
  directionsByItem: "/api/directions/by-item",
  transcribe: "/api/transcribe",
  speechStatus: "/api/speech/status",
  resolveEntity: "/api/query/resolve-entity",
  queryPreview: "/api/query/preview",
  queryInformation: "/api/query/information",
  interactions: "/api/interactions",
  finalizeInteraction: (requestId) =>
    `/api/interactions/${encodeURIComponent(requestId)}/finalize`,
  session: (sessionId) => `/api/sessions/${encodeURIComponent(sessionId)}`,
  evaluationSummary: "/api/evaluation/summary",
});

export const INTENTS = Object.freeze({
  INFORMATION: "information",
  DIRECTIONS: "directions",
  MAP: "map",
  MAP_ONLY: "map_only",
});

export const CONTEXT_RESOLUTION_LABELS = Object.freeze({
  explicit: "Explicit name match",
  visitor_confirmation: "Confirmed by visitor",
  content_context: "From last viewed item",
  "content context": "From last viewed item",
  current_location_context: "From current location",
  "current location context": "From current location",
  exact_name: "Exact museum name",
  alternative_name: "Alternative museum name",
  phonetic_alias: "Recognized spoken name",
  item_id: "Museum item identifier",
  distinctive_tag: "Distinctive museum term",
  fuzzy_name: "Close museum name match",
  nearest_destination: "Nearest matching facility",
});

export function formatResolutionMethod(method) {
  if (!method) return null;
  return CONTEXT_RESOLUTION_LABELS[method] || method;
}
