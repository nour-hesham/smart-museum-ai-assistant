const ACCENT_CLASSIFIER_MODEL =
  "microsoft/wavlm-base-plus accent classifier";
const ARABIC_ADAPTER_MODEL = "whisper-small.en-lora-arabic";
const CHINESE_ADAPTER_MODEL = "whisper-small.en-lora-chinese";
const GENERAL_ASR_MODEL = "general · openai/whisper-small";

const TEST_SCENARIOS = Object.freeze({
  information: Object.freeze({
    transcript: "Tell me about the Golden Throne",
    audio_file: "audio-tests/information-golden-throne-arabic.wav",
    accent_label: "arabic_english",
    accent_confidence: 0.91,
    classifier_model_used: ACCENT_CLASSIFIER_MODEL,
    routing_decision: "accent_adapter",
    routing_reason: "high_confidence",
    model_used: ARABIC_ADAPTER_MODEL,
    quality_ok: true,
    fallback_intent: { name: "information", confidence: 0.96 },
    fallback_entity: {
      entity_type: "artifact",
      item_id: "golden_throne",
      node_key: "node_golden_throne",
      label: "Golden Throne",
      resolution_method: "explicit",
    },
  }),
  information_context: Object.freeze({
    transcript: "Tell me about this",
    audio_file: "audio-tests/context-tell-me-about-this-other.wav",
    accent_label: "other",
    accent_confidence: 0.85,
    classifier_model_used: ACCENT_CLASSIFIER_MODEL,
    routing_decision: "general_asr",
    routing_reason: "other_class",
    model_used: GENERAL_ASR_MODEL,
    quality_ok: true,
    fallback_intent: { name: "information", confidence: 0.94 },
    requires_context: true,
  }),
  map: Object.freeze({
    transcript: "Show me the museum map",
    audio_file: "audio-tests/map-show-museum-map-chinese.wav",
    accent_label: "chinese_english",
    accent_confidence: 0.88,
    classifier_model_used: ACCENT_CLASSIFIER_MODEL,
    routing_decision: "accent_adapter",
    routing_reason: "high_confidence",
    model_used: CHINESE_ADAPTER_MODEL,
    quality_ok: true,
    fallback_intent: { name: "map", confidence: 0.98 },
    fallback_entity: null,
  }),
  directions_tutankhamun: Object.freeze({
    transcript: "How do I reach Tutankhamun Galleries",
    audio_file: "audio-tests/direction-01-tutankhamun-arabic.wav",
    accent_label: "arabic_english",
    accent_confidence: 0.87,
    classifier_model_used: ACCENT_CLASSIFIER_MODEL,
    routing_decision: "accent_adapter",
    routing_reason: "high_confidence",
    model_used: ARABIC_ADAPTER_MODEL,
    quality_ok: true,
    fallback_intent: { name: "directions", confidence: 0.96 },
    fallback_entity: {
      entity_type: "hall",
      item_id: "tutankhamun_galleries",
      node_key: "node_tutankhamun_galleries",
      label: "Tutankhamun Galleries",
      resolution_method: "explicit",
    },
  }),
  directions_greek_roman: Object.freeze({
    transcript: "Take me to the Greek Roman Hall",
    audio_file: "audio-tests/direction-02-greek-roman-chinese.wav",
    accent_label: "chinese_english",
    accent_confidence: 0.9,
    classifier_model_used: ACCENT_CLASSIFIER_MODEL,
    routing_decision: "accent_adapter",
    routing_reason: "high_confidence",
    model_used: CHINESE_ADAPTER_MODEL,
    quality_ok: true,
    fallback_intent: { name: "directions", confidence: 0.97 },
    fallback_entity: {
      entity_type: "hall",
      item_id: "greek_roman_hall",
      node_key: "node_greek_roman_hall",
      label: "Greek Roman Hall",
      resolution_method: "explicit",
    },
  }),
  directions_restroom: Object.freeze({
    transcript: "Where is the nearest restroom?",
    audio_file: "audio-tests/direction-03-nearest-restroom-other.wav",
    accent_label: "other",
    accent_confidence: 0.92,
    classifier_model_used: ACCENT_CLASSIFIER_MODEL,
    routing_decision: "general_asr",
    routing_reason: "other_class",
    model_used: GENERAL_ASR_MODEL,
    quality_ok: true,
    fallback_intent: { name: "directions", confidence: 0.95 },
    fallback_entity: {
      entity_type: "facility",
      item_id: null,
      node_key: "node_rest_room_facilities",
      label: "Rest Room — Facilities",
      resolution_method: "nearest_destination",
    },
  }),
});

export function getSpeechTestScenario(scenarioId) {
  const scenario = TEST_SCENARIOS[scenarioId];
  return scenario ? { ...scenario } : null;
}

export const directionTestScenarioIds = Object.freeze([
  "directions_tutankhamun",
  "directions_greek_roman",
  "directions_restroom",
]);

export const speechTestOptions = Object.freeze([
  { id: "information", label: "Information" },
  { id: "information_context", label: "Context" },
  { id: "directions", label: "Direction" },
  { id: "map", label: "Map" },
]);
