import test from "node:test";
import assert from "node:assert/strict";

import {
  extensionForMimeType,
  normalizeVoicePreview,
} from "../src/services/speech_contracts.js";

test("maps browser audio MIME types to safe filenames", () => {
  assert.equal(extensionForMimeType("audio/webm;codecs=opus"), "webm");
  assert.equal(extensionForMimeType("audio/mp4"), "m4a");
  assert.equal(extensionForMimeType("audio/wav"), "wav");
  assert.equal(extensionForMimeType("audio/ogg;codecs=opus"), "ogg");
});

test("normalizes live low-confidence general-ASR metadata", () => {
  const result = normalizeVoicePreview({
    transcript: "Show me the museum map.",
    accent_label: "indian_english",
    accent_confidence: 0.62,
    classifier_model_used: "classifier-v2",
    routing_decision: "general_asr",
    routing_reason: "low_confidence",
    model_used: "general · openai/whisper-small",
    quality_ok: true,
    audio_duration_seconds: 2.4,
    processing_latency_ms: 900,
  });

  assert.equal(result.routing_decision, "general_asr");
  assert.equal(result.routing_reason, "low_confidence");
  assert.equal(result.accent_confidence, 0.62);
  assert.equal(result.quality_ok, true);
});

test("allows an empty transcript only when quality is false", () => {
  const lowQuality = normalizeVoicePreview({
    transcript: "",
    quality_ok: false,
    quality_reason: "empty_transcript",
  });
  assert.equal(lowQuality.quality_ok, false);
  assert.equal(lowQuality.transcript, "");

  assert.throws(
    () => normalizeVoicePreview({ transcript: "", quality_ok: true }),
    /No reliable transcript/,
  );
});

test("preserves query-level reliability on a combined voice preview", () => {
  const result = normalizeVoicePreview({
    transcript: "Tell me about the luggage.",
    accent_label: "unknown",
    accent_confidence: 0,
    classifier_model_used: "not_run",
    routing_decision: "general_asr",
    routing_reason: "routing_disabled",
    model_used: "general · openai/whisper-small",
    quality_ok: true,
    status: "clarification",
    intent: { name: "information", confidence: 0.96 },
    needs_clarification: true,
    clarification_type: "transcript",
    transcript_reliability: {
      level: "uncertain",
      score: 0.52,
      reason: "unrecognized_museum_entity",
      retry_recommended: true,
    },
  });

  assert.equal(result.intent.name, "information");
  assert.equal(result.clarification_type, "transcript");
  assert.equal(result.transcript_reliability.reason, "unrecognized_museum_entity");
});

test("preserves speech interaction trace identifiers", () => {
  const result = normalizeVoicePreview({
    request_id: "00000000-0000-4000-8000-000000000654",
    interaction_id: 7,
    transcript: "Show me the museum map.",
    accent_label: "unknown",
    accent_confidence: 0,
    classifier_model_used: "not_run",
    routing_decision: "general_asr",
    routing_reason: "routing_disabled",
    model_used: "general · openai/whisper-small",
    quality_ok: true,
  });

  assert.equal(result.request_id, "00000000-0000-4000-8000-000000000654");
  assert.equal(result.interaction_id, 7);
});
