function normalizeConfidence(value) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) return null;
  if (numeric > 1 && numeric <= 100) return numeric / 100;
  return Math.max(0, Math.min(1, numeric));
}

export function normalizeIntent(rawIntent) {
  if (!rawIntent) return null;

  if (typeof rawIntent === "string") {
    return {
      name: rawIntent,
      confidence: null,
      method: null,
      matched_signals: [],
    };
  }

  return {
    name: rawIntent.name || rawIntent.intent || rawIntent.label || null,
    confidence: normalizeConfidence(
      rawIntent.confidence ?? rawIntent.intent_confidence,
    ),
    method: rawIntent.method || null,
    matched_signals: Array.isArray(rawIntent.matched_signals)
      ? rawIntent.matched_signals
      : [],
  };
}

export function normalizeEntity(rawEntity) {
  if (!rawEntity) return null;

  return {
    entity_type: rawEntity.entity_type || rawEntity.type || null,
    item_id: rawEntity.item_id || null,
    node_key: rawEntity.node_key || rawEntity.destination_node_key || null,
    label: rawEntity.label || rawEntity.name || rawEntity.entity_name || null,
    resolution_method: rawEntity.resolution_method || null,
    confidence: normalizeConfidence(rawEntity.confidence),
    matched_text: rawEntity.matched_text || null,
    matched_source: rawEntity.matched_source || null,
  };
}

export function normalizeQueryPreviewResponse(rawResponse) {
  const data = rawResponse || {};

  return {
    request_id: data.request_id || null,
    interaction_id: data.interaction_id ?? null,
    status: data.status || (data.needs_clarification ? "clarification" : "resolved"),
    intent: normalizeIntent(data.intent),
    intent_candidates: Array.isArray(data.intent_candidates)
      ? data.intent_candidates.map(normalizeIntent).filter(Boolean)
      : [],
    entity: normalizeEntity(data.entity || data.resolved_entity),
    entity_candidates: Array.isArray(data.entity_candidates)
      ? data.entity_candidates.map(normalizeEntity).filter(Boolean)
      : [],
    needs_clarification: Boolean(data.needs_clarification),
    clarification_type: data.clarification_type || null,
    clarification_message: data.clarification_message || null,
    transcript_reliability: data.transcript_reliability
      ? {
          level: data.transcript_reliability.level || null,
          score: normalizeConfidence(data.transcript_reliability.score),
          reason: data.transcript_reliability.reason || null,
          retry_recommended: Boolean(
            data.transcript_reliability.retry_recommended,
          ),
        }
      : null,
    normalized_query: data.normalized_query || null,
  };
}

export function normalizeEntityResolutionResponse(rawResponse) {
  const data = rawResponse || {};

  return {
    request_id: data.request_id || null,
    interaction_id: data.interaction_id ?? null,
    status: data.status || (data.needs_clarification ? "clarification" : "resolved"),
    entity: normalizeEntity(data.entity),
    candidates: Array.isArray(data.candidates)
      ? data.candidates.map(normalizeEntity).filter(Boolean)
      : [],
    needs_clarification: Boolean(data.needs_clarification),
    clarification_message: data.clarification_message || null,
    normalized_query: data.normalized_query || null,
  };
}
