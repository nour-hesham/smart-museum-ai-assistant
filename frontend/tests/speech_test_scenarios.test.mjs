import test from "node:test";
import assert from "node:assert/strict";

import {
  directionTestScenarioIds,
  getSpeechTestScenario,
  speechTestOptions,
} from "../src/services/speech_test_scenarios.js";

test("exposes exactly the four requested test-query controls", () => {
  assert.deepEqual(
    speechTestOptions.map(({ id, label }) => ({ id, label })),
    [
      { id: "information", label: "Information" },
      { id: "information_context", label: "Context" },
      { id: "directions", label: "Direction" },
      { id: "map", label: "Map" },
    ],
  );
});

test("uses the final bundle model identifiers for fixed previews", () => {
  const information = getSpeechTestScenario("information");
  assert.equal(information.transcript, "Tell me about the Golden Throne");
  assert.equal(information.accent_label, "arabic_english");
  assert.equal(information.accent_confidence, 0.91);
  assert.equal(information.model_used, "whisper-small.en-lora-arabic");
  assert.equal(
    information.audio_file,
    "audio-tests/information-golden-throne-arabic.wav",
  );
  assert.equal(
    information.classifier_model_used,
    "microsoft/wavlm-base-plus accent classifier",
  );

  const map = getSpeechTestScenario("map");
  assert.equal(map.transcript, "Show me the museum map");
  assert.equal(map.accent_label, "chinese_english");
  assert.equal(map.accent_confidence, 0.88);
  assert.equal(map.model_used, "whisper-small.en-lora-chinese");
  assert.equal(map.audio_file, "audio-tests/map-show-museum-map-chinese.wav");

  const context = getSpeechTestScenario("information_context");
  assert.equal(context.transcript, "Tell me about this");
  assert.equal(context.accent_label, "other");
  assert.equal(context.accent_confidence, 0.85);
  assert.equal(context.model_used, "general · openai/whisper-small");
  assert.equal(
    context.audio_file,
    "audio-tests/context-tell-me-about-this-other.wav",
  );
});

test("cycles through the three requested direction preview records", () => {
  assert.deepEqual(directionTestScenarioIds, [
    "directions_tutankhamun",
    "directions_greek_roman",
    "directions_restroom",
  ]);

  const first = getSpeechTestScenario(directionTestScenarioIds[0]);
  assert.equal(first.transcript, "How do I reach Tutankhamun Galleries");
  assert.equal(first.accent_label, "arabic_english");
  assert.equal(first.accent_confidence, 0.87);
  assert.equal(first.model_used, "whisper-small.en-lora-arabic");
  assert.equal(
    first.audio_file,
    "audio-tests/direction-01-tutankhamun-arabic.wav",
  );

  const second = getSpeechTestScenario(directionTestScenarioIds[1]);
  assert.equal(second.transcript, "Take me to the Greek Roman Hall");
  assert.equal(second.accent_label, "chinese_english");
  assert.equal(second.accent_confidence, 0.9);
  assert.equal(second.model_used, "whisper-small.en-lora-chinese");
  assert.equal(
    second.audio_file,
    "audio-tests/direction-02-greek-roman-chinese.wav",
  );

  const third = getSpeechTestScenario(directionTestScenarioIds[2]);
  assert.equal(third.transcript, "Where is the nearest restroom?");
  assert.equal(third.accent_label, "other");
  assert.equal(third.accent_confidence, 0.92);
  assert.equal(third.model_used, "general · openai/whisper-small");
  assert.equal(
    third.audio_file,
    "audio-tests/direction-03-nearest-restroom-other.wav",
  );
});
