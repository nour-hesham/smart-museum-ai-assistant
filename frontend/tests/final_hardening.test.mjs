import test from "node:test";
import assert from "node:assert/strict";

import { API_ENDPOINTS } from "../src/contracts/api_contracts.js";
import {
  getApiErrorCode,
  getApiErrorMessage,
  getApiRequestId,
} from "../src/services/api_error.js";


test("exposes final readiness and lifecycle endpoints", () => {
  assert.equal(API_ENDPOINTS.readiness, "/api/readiness");
  assert.equal(
    API_ENDPOINTS.finalizeInteraction("abc-123"),
    "/api/interactions/abc-123/finalize",
  );
});


test("maps technical speech errors to visitor-safe messages", () => {
  const error = {
    response: {
      data: {
        error: {
          code: "speech_model_warming_up",
          message: "internal detail should not be preferred",
          request_id: "trace-1",
        },
      },
    },
  };
  assert.equal(getApiErrorCode(error), "speech_model_warming_up");
  assert.equal(getApiRequestId(error), "trace-1");
  assert.match(getApiErrorMessage(error, "fallback"), /still preparing/i);
});


test("does not expose raw JavaScript exception text to visitors", () => {
  const message = getApiErrorMessage(
    new Error("C:/private/model/cache failed"),
    "The request could not be completed.",
  );
  assert.match(
    message,
    /request could not be completed|network connection is unavailable/i,
  );
  assert.doesNotMatch(message, /private|cache|C:\//i);
});
