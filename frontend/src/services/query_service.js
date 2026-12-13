import { api } from "../api.js";
import { API_ENDPOINTS } from "../contracts/api_contracts.js";
import { getSessionId } from "./session_service.js";
import {
  normalizeEntityResolutionResponse,
  normalizeQueryPreviewResponse,
} from "./query_contracts.js";

function buildContextPayload({ currentLocation, contentContextItem }) {
  return {
    current_node_key: currentLocation?.node_key || null,
    current_item_id: contentContextItem?.item_id || null,
  };
}

export async function analyzeTranscript({
  transcript,
  requestId = null,
  currentLocation = null,
  contentContextItem = null,
}) {
  const response = await api.post(
    API_ENDPOINTS.queryPreview,
    {
      session_id: getSessionId(),
      request_id: requestId,
      transcript,
      ...buildContextPayload({ currentLocation, contentContextItem }),
    },
    { timeout: 30000 },
  );

  return normalizeQueryPreviewResponse(response.data);
}

export async function resolveEntityForIntent({
  transcript,
  intentName,
  requestId = null,
  currentLocation = null,
  contentContextItem = null,
}) {
  if (!["information", "directions"].includes(intentName)) {
    return {
      status: "resolved",
      entity: null,
      candidates: [],
      needs_clarification: false,
      clarification_message: null,
      normalized_query: transcript,
    };
  }

  const response = await api.post(
    API_ENDPOINTS.resolveEntity,
    {
      session_id: getSessionId(),
      request_id: requestId,
      transcript,
      scope: intentName,
      ...buildContextPayload({ currentLocation, contentContextItem }),
    },
    { timeout: 30000 },
  );

  return normalizeEntityResolutionResponse(response.data);
}
