const VISITOR_MESSAGES = Object.freeze({
  audio_invalid: "The recording could not be read. Please record the request again.",
  audio_conversion_failed: "The recording format could not be processed. Please try again.",
  speech_inference_timeout: "Speech recognition took too long. Please try again in a moment.",
  speech_model_warming_up: "The speech model is still preparing. Please try again shortly.",
  speech_model_unavailable: "Speech recognition is temporarily unavailable. Please try again shortly.",
  speech_runtime_not_ready: "Speech recognition is not ready yet. Please try again shortly.",
  transcript_unreliable: "We may have misunderstood the recording. Please speak again.",
  intent_unresolved: "We could not identify the type of request. Please say it again clearly.",
  entity_unresolved: "We could not identify the museum item or destination. Please say its name again.",
  rag_provider_unavailable: "The museum information service is temporarily unavailable. Please try again shortly.",
  rag_not_in_document: "That detail is not available in the museum item document.",
  route_not_found: "We could not find a route from the current location. Scan a nearby QR code and try again.",
  database_unavailable: "The museum data service is temporarily unavailable. Please try again shortly.",
  network_error: "The network connection is unavailable. Reconnect, then try again.",
  internal_server_error: "The service encountered an unexpected problem. Please try again.",
});

function validationDetailToMessage(detail) {
  if (!Array.isArray(detail)) return null;

  const messages = detail
    .map((entry) => entry?.msg || entry?.message)
    .filter((message) => typeof message === "string" && message.trim());

  return messages.length ? messages.join(" ") : null;
}

export function getApiErrorCode(error) {
  return error?.response?.data?.error?.code || error?.code || null;
}

export function getApiRequestId(error) {
  return (
    error?.response?.data?.error?.request_id ||
    error?.response?.headers?.["x-request-id"] ||
    null
  );
}

export function getApiErrorMessage(error, fallbackMessage) {
  const payload = error?.response?.data;
  const code = getApiErrorCode(error);

  if (code && VISITOR_MESSAGES[code]) return VISITOR_MESSAGES[code];

  if (typeof payload?.error?.message === "string") {
    return payload.error.message;
  }

  if (typeof payload?.detail === "string") {
    return payload.detail;
  }

  const validationMessage = validationDetailToMessage(
    payload?.error?.details?.errors || payload?.detail,
  );
  if (validationMessage) return validationMessage;

  if (error?.code === "ECONNABORTED") {
    return "The request took too long. Please try again.";
  }

  if (typeof navigator !== "undefined" && !navigator.onLine) {
    return VISITOR_MESSAGES.network_error;
  }

  return fallbackMessage || "The request could not be completed. Please try again.";
}
