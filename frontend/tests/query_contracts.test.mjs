import test from "node:test";
import assert from "node:assert/strict";

import {
  normalizeEntityResolutionResponse,
  normalizeQueryPreviewResponse,
} from "../src/services/query_contracts.js";

test("normalizes a resolved query preview", () => {
  const result = normalizeQueryPreviewResponse({
    status: "resolved",
    intent: {
      name: "directions",
      confidence: 0.93,
      method: "deterministic_rules",
      matched_signals: ["where_is_destination"],
    },
    entity: {
      entity_type: "artifact",
      item_id: "golden_throne",
      node_key: "node_golden_throne",
      label: "Golden Throne",
      resolution_method: "exact_name",
      confidence: 1,
    },
    needs_clarification: false,
  });

  assert.equal(result.status, "resolved");
  assert.equal(result.intent.name, "directions");
  assert.equal(result.entity.item_id, "golden_throne");
  assert.equal(result.needs_clarification, false);
});

test("preserves clarification candidates", () => {
  const result = normalizeQueryPreviewResponse({
    status: "clarification",
    intent: { name: "directions", confidence: 0.9 },
    entity_candidates: [
      {
        entity_type: "facility",
        node_key: "node_starbucks",
        label: "Starbucks",
        confidence: 1,
      },
      {
        entity_type: "facility",
        node_key: "node_thirty_north",
        label: "30 North",
        confidence: 1,
      },
    ],
    needs_clarification: true,
    clarification_type: "entity",
    clarification_message: "Which café do you mean?",
  });

  assert.equal(result.status, "clarification");
  assert.equal(result.entity_candidates.length, 2);
  assert.equal(result.clarification_type, "entity");
});

test("normalizes entity-resolution responses", () => {
  const result = normalizeEntityResolutionResponse({
    status: "resolved",
    entity: {
      entity_type: "hall",
      item_id: "facilities",
      node_key: "node_facilities",
      label: "Facilities",
      resolution_method: "current_location_context",
      confidence: 0.92,
    },
    needs_clarification: false,
  });

  assert.equal(result.entity.item_id, "facilities");
  assert.equal(result.entity.resolution_method, "current_location_context");
  assert.equal(result.needs_clarification, false);
});

test("preserves transcript reliability clarification metadata", () => {
  const result = normalizeQueryPreviewResponse({
    status: "clarification",
    intent: {
      name: "information",
      confidence: 0.96,
      method: "deterministic_rules",
    },
    entity: null,
    entity_candidates: [],
    needs_clarification: true,
    clarification_type: "transcript",
    clarification_message: "Please say the museum item name again.",
    transcript_reliability: {
      level: "uncertain",
      score: 0.52,
      reason: "unrecognized_museum_entity",
      retry_recommended: true,
    },
  });

  assert.equal(result.intent.name, "information");
  assert.equal(result.clarification_type, "transcript");
  assert.equal(result.entity_candidates.length, 0);
  assert.equal(result.transcript_reliability.level, "uncertain");
  assert.equal(result.transcript_reliability.retry_recommended, true);
});

test("preserves Mission 3.8 trace identifiers", () => {
  const result = normalizeQueryPreviewResponse({
    request_id: "00000000-0000-4000-8000-000000000321",
    interaction_id: 42,
    status: "resolved",
    intent: { name: "map", confidence: 0.98 },
    needs_clarification: false,
  });

  assert.equal(result.request_id, "00000000-0000-4000-8000-000000000321");
  assert.equal(result.interaction_id, 42);
});
