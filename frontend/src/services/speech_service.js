import { api } from "../api.js";
import { API_ENDPOINTS } from "../contracts/api_contracts.js";
import { analyzeTranscript } from "./query_service.js";
import { getSessionId } from "./session_service.js";
import { extensionForMimeType, normalizeVoicePreview } from "./speech_contracts.js";

import {
  getSpeechTestScenario,
} from "./speech_test_scenarios.js";

const delay = (milliseconds) =>
  new Promise((resolve) => window.setTimeout(resolve, milliseconds));

export async function getSpeechStatus() {
  const response = await api.get(API_ENDPOINTS.speechStatus, { timeout: 15000 });
  return response.data;
}

async function transcribeLive(audioBlob, metadata) {
  if (!audioBlob) throw new Error("No recorded audio was available to upload.");

  const formData = new FormData();
  const extension = extensionForMimeType(audioBlob.type);
  formData.append("audio", audioBlob, `museum-query.${extension}`);
  formData.append("duration_seconds", String(metadata.durationSeconds || 0));
  formData.append("session_id", getSessionId());
  if (metadata.currentItemId) {
    formData.append("current_item_id", metadata.currentItemId);
  }
  if (metadata.currentNodeKey) {
    formData.append("current_node_key", metadata.currentNodeKey);
  }

  const response = await api.post(API_ENDPOINTS.transcribe, formData, {
    timeout: 320000,
  });

  return response.data;
}

function buildTestContextEntity(selectedScenario, currentLocation, contentContextItem) {
  if (!selectedScenario.requires_context) {
    return selectedScenario.fallback_entity || null;
  }

  const contextItem = contentContextItem ||
    (currentLocation?.item_id
      ? {
          item_id: currentLocation.item_id,
          name: currentLocation.label || currentLocation.name,
          item_type: currentLocation.node_type,
          node_key: currentLocation.node_key,
        }
      : null);

  return contextItem
    ? {
        entity_type: contextItem.item_type || "museum_item",
        item_id: contextItem.item_id,
        node_key: contextItem.node_key || null,
        label: contextItem.name || contextItem.label,
        resolution_method: contentContextItem
          ? "content_context"
          : "current_location_context",
      }
    : null;
}

async function attachLiveQueryAnalysis(transcription, context) {
  const analysis = await analyzeTranscript({
    transcript: transcription.transcript,
    requestId: transcription.request_id || null,
    currentLocation: context.currentLocation,
    contentContextItem: context.contentContextItem,
  });

  return {
    ...transcription,
    ...analysis,
    query_is_live: true,
  };
}

/**
 * Stable frontend boundary for live speech and fixed test-query fallbacks.
 *
 * A selected test scenario bypasses audio transcription but still uses the
 * real query-preview endpoint when VITE_QUERY_MODE=live. This keeps intent
 * detection and entity resolution connected to the working backend.
 */
export async function processVoiceQuery({
  audioBlob,
  durationSeconds,
  testScenario = null,
  currentLocation = null,
  contentContextItem = null,
}) {
  const speechMode = (import.meta.env.VITE_SPEECH_MODE || "mock").toLowerCase();
  const queryMode = (import.meta.env.VITE_QUERY_MODE || "live").toLowerCase();
  const selectedScenario = testScenario
    ? getSpeechTestScenario(testScenario)
    : null;

  if (testScenario && !selectedScenario) {
    throw new Error(`Unknown test query scenario: ${testScenario}`);
  }

  let transcription;

  if (selectedScenario) {
    await delay(350);
    transcription = {
      transcript: selectedScenario.transcript,
      accent_label: selectedScenario.accent_label,
      accent_confidence: selectedScenario.accent_confidence,
      classifier_model_used: selectedScenario.classifier_model_used,
      routing_decision: selectedScenario.routing_decision,
      routing_reason: selectedScenario.routing_reason,
      model_used: selectedScenario.model_used,
      quality_ok: selectedScenario.quality_ok,
      quality_reason: null,
      is_mock: true,
      speech_is_mock: true,
      test_scenario: testScenario,
    };
  } else if (speechMode === "mock") {
    const defaultScenario = getSpeechTestScenario("information");
    await delay(350);
    transcription = {
      transcript: defaultScenario.transcript,
      accent_label: defaultScenario.accent_label,
      accent_confidence: defaultScenario.accent_confidence,
      classifier_model_used: defaultScenario.classifier_model_used,
      routing_decision: defaultScenario.routing_decision,
      routing_reason: defaultScenario.routing_reason,
      model_used: defaultScenario.model_used,
      quality_ok: defaultScenario.quality_ok,
      quality_reason: null,
      is_mock: true,
      speech_is_mock: true,
      test_scenario: "information",
    };
  } else {
    transcription = {
      ...(await transcribeLive(audioBlob, {
        durationSeconds,
        currentItemId: contentContextItem?.item_id || currentLocation?.item_id || null,
        currentNodeKey: currentLocation?.node_key || null,
      })),
      is_mock: false,
      speech_is_mock: false,
    };
  }

  const normalizedSpeech = normalizeVoicePreview(transcription);
  if (!normalizedSpeech.quality_ok) return normalizedSpeech;

  if (queryMode === "live") {
    return normalizeVoicePreview(
      await attachLiveQueryAnalysis(transcription, {
        currentLocation,
        contentContextItem,
      }),
    );
  }

  const fallbackScenario = selectedScenario || getSpeechTestScenario("information");
  const fallbackEntity = buildTestContextEntity(
    fallbackScenario,
    currentLocation,
    contentContextItem,
  );

  return normalizeVoicePreview({
    ...transcription,
    intent: fallbackScenario.fallback_intent,
    entity: fallbackEntity,
    status: fallbackEntity || fallbackScenario.fallback_intent?.name === "map"
      ? "resolved"
      : "clarification",
    needs_clarification:
      !fallbackEntity && fallbackScenario.fallback_intent?.name !== "map",
    clarification_type:
      !fallbackEntity && fallbackScenario.fallback_intent?.name !== "map"
        ? "entity"
        : null,
    clarification_message:
      !fallbackEntity && fallbackScenario.fallback_intent?.name !== "map"
        ? "Please say the museum item or destination name."
        : null,
    query_is_live: false,
  });
}
