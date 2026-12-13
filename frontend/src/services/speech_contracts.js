import { normalizeEntity, normalizeIntent } from "./query_contracts.js";

function normalizeConfidence(value) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return null;
  if (numeric > 1 && numeric <= 100) return numeric / 100;
  return Math.max(0, Math.min(1, numeric));
}

export function extensionForMimeType(mimeType = "") {
  const normalized = mimeType.toLowerCase();
  if (normalized.includes("wav")) return "wav";
  if (normalized.includes("ogg")) return "ogg";
  if (normalized.includes("mp4") || normalized.includes("m4a")) return "m4a";
  return "webm";
}

export function normalizeVoicePreview(rawResult) {
  const qualityOk = rawResult?.quality_ok ?? rawResult?.transcript_quality ?? true;
  const transcript = String(rawResult?.transcript || "").trim();

  if (!transcript && qualityOk) {
    const transcriptError = new Error(
      "No reliable transcript was produced. Please speak again.",
    );
    transcriptError.code = "EMPTY_TRANSCRIPT";
    throw transcriptError;
  }

  return {
    request_id: rawResult.request_id || null,
    interaction_id: rawResult.interaction_id ?? null,
    transcript,
    raw_transcript: String(rawResult?.raw_transcript || transcript).trim(),
    transcript_normalized: Boolean(rawResult?.transcript_normalized),
    normalization_corrections: Array.isArray(rawResult?.normalization_corrections)
      ? rawResult.normalization_corrections
      : [],
    accent_label:
      rawResult.accent_label || rawResult.accent || "Unknown accent",
    accent_confidence: normalizeConfidence(
      rawResult.accent_confidence ?? rawResult.confidence,
    ),
    classifier_model_used:
      rawResult.classifier_model_used || "Not reported",
    routing_decision: rawResult.routing_decision || "general_asr",
    routing_reason: rawResult.routing_reason || "not_reported",
    model_used: rawResult.model_used || rawResult.model || "Unknown model",
    quality_ok: Boolean(qualityOk),
    quality_reason: rawResult.quality_reason || null,
    audio_duration_seconds: Number(rawResult.audio_duration_seconds || 0),
    processing_latency_ms: Number(rawResult.processing_latency_ms || 0),
    intent: normalizeIntent(
      rawResult.intent || {
        name: rawResult.intent_name,
        confidence: rawResult.intent_confidence,
      },
    ),
    intent_candidates: Array.isArray(rawResult.intent_candidates)
      ? rawResult.intent_candidates.map(normalizeIntent).filter(Boolean)
      : [],
    entity: normalizeEntity(rawResult.entity || rawResult.resolved_entity),
    entity_candidates: Array.isArray(rawResult.entity_candidates)
      ? rawResult.entity_candidates.map(normalizeEntity).filter(Boolean)
      : [],
    status: rawResult.status || "resolved",
    needs_clarification: Boolean(rawResult.needs_clarification),
    clarification_type: rawResult.clarification_type || null,
    clarification_message: rawResult.clarification_message || null,
    transcript_reliability: rawResult.transcript_reliability
      ? {
          level: rawResult.transcript_reliability.level || null,
          score: normalizeConfidence(rawResult.transcript_reliability.score),
          reason: rawResult.transcript_reliability.reason || null,
          retry_recommended: Boolean(
            rawResult.transcript_reliability.retry_recommended,
          ),
        }
      : null,
    normalized_query: rawResult.normalized_query || null,
    is_mock: Boolean(rawResult.is_mock),
    speech_is_mock: Boolean(rawResult.speech_is_mock ?? rawResult.is_mock),
    query_is_live: Boolean(rawResult.query_is_live),
  };
}
