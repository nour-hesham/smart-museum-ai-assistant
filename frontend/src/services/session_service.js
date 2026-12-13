import { api } from "../api.js";
import { API_ENDPOINTS } from "../contracts/api_contracts.js";

const SESSION_KEY = "gem.sessionId";
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function createUuidFallback() {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (character) => {
    const random = Math.floor(Math.random() * 16);
    const value = character === "x" ? random : (random & 0x3) | 0x8;
    return value.toString(16);
  });
}

function createSessionId() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID();
  return createUuidFallback();
}

/**
 * Returns one anonymous RFC 4122-compatible session UUID for the current tab.
 * It survives refreshes through sessionStorage and clears with the session.
 */
export function getSessionId() {
  try {
    const existing = window.sessionStorage.getItem(SESSION_KEY);
    if (existing && UUID_PATTERN.test(existing)) return existing;

    const created = createSessionId();
    window.sessionStorage.setItem(SESSION_KEY, created);
    return created;
  } catch (error) {
    console.warn("Could not persist the museum interaction session ID.", error);
    return createSessionId();
  }
}

/**
 * Synchronize only anonymous museum context. Failure is intentionally silent so
 * logging cannot interrupt QR, speech, RAG, map, or directions interactions.
 */
export async function syncSessionState({
  currentItemId = null,
  currentNodeKey = null,
  lastIntent = null,
  lastDestinationNodeKey = null,
  status = "active",
} = {}) {
  const mode = (import.meta.env.VITE_LOG_MODE || "off").toLowerCase();
  if (mode !== "live") return false;

  try {
    await api.put(
      API_ENDPOINTS.session(getSessionId()),
      {
        current_item_id: currentItemId,
        current_node_key: currentNodeKey,
        last_intent: lastIntent,
        last_destination_node_key: lastDestinationNodeKey,
        status,
      },
      { timeout: 10000 },
    );
    return true;
  } catch (error) {
    console.warn("Session logging was unavailable; visitor flow continues.", error);
    return false;
  }
}


/** Mark the tab-scoped anonymous session complete without delaying page unload. */
export function endSessionState() {
  const mode = (import.meta.env.VITE_LOG_MODE || "off").toLowerCase();
  if (mode !== "live") return;

  const endpoint = API_ENDPOINTS.session(getSessionId());
  const baseUrl = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/$/, "");
  const url = `${baseUrl}${endpoint}`;
  try {
    void fetch(url, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status: "completed" }),
      keepalive: true,
    });
  } catch (error) {
    console.warn("Could not mark the anonymous museum session complete.", error);
  }
}

/** Finalize an existing request without interrupting the visitor flow. */
export async function finalizeInteraction({
  requestId,
  status,
  errorCode = null,
  fallbackType = null,
  metadata = {},
}) {
  const mode = (import.meta.env.VITE_LOG_MODE || "off").toLowerCase();
  if (mode !== "live" || !requestId) return false;

  try {
    await api.patch(
      API_ENDPOINTS.finalizeInteraction(requestId),
      {
        session_id: getSessionId(),
        status,
        error_code: errorCode,
        fallback_type: fallbackType,
        metadata,
      },
      { timeout: 10000 },
    );
    return true;
  } catch (error) {
    console.warn("Interaction finalization was unavailable; visitor flow continues.", error);
    return false;
  }
}

/** Best-effort keepalive cancellation for a request abandoned with the tab. */
export function finalizeInteractionOnPageHide(requestId) {
  const mode = (import.meta.env.VITE_LOG_MODE || "off").toLowerCase();
  if (mode !== "live" || !requestId) return;

  const endpoint = API_ENDPOINTS.finalizeInteraction(requestId);
  const baseUrl = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/$/, "");
  const url = `${baseUrl}${endpoint}`;
  try {
    void fetch(url, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: getSessionId(),
        status: "cancelled",
        error_code: null,
        fallback_type: "page_abandoned",
        metadata: { source: "pagehide" },
      }),
      keepalive: true,
    });
  } catch (error) {
    console.warn("Could not finalize the abandoned interaction.", error);
  }
}

/** Read final deployment readiness without exposing configuration secrets. */
export async function getApplicationReadiness() {
  const response = await api.get(API_ENDPOINTS.readiness, { timeout: 15000 });
  return response.data;
}
