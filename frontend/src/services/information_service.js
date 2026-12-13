import { api } from "../api.js";
import { API_ENDPOINTS } from "../contracts/api_contracts.js";
import { getSessionId } from "./session_service.js";

const delay = (milliseconds) =>
  new Promise((resolve) => window.setTimeout(resolve, milliseconds));

const SECTION_RULES = [
  {
    keywords: ["made", "material", "constructed", "built", "stone", "gold"],
    headings: ["MATERIALS AND CONSTRUCTION", "MATERIAL", "CONSTRUCTION"],
  },
  {
    keywords: ["important", "significance", "special", "famous", "matter"],
    headings: ["SIGNIFICANCE"],
  },
  {
    keywords: ["when", "period", "dynasty", "history", "historical", "discovered"],
    headings: ["HISTORICAL OR CONTEXTUAL BACKGROUND", "HISTORICAL CONTEXT"],
  },
  {
    keywords: ["purpose", "used", "function", "why"],
    headings: ["FUNCTION OR PURPOSE"],
  },
  {
    keywords: ["where", "location", "hall", "floor"],
    headings: ["LOCATION", "MAP CONTEXT"],
  },
];

function normalizeText(value) {
  return String(value || "")
    .replace(/\r/g, "")
    .replace(/[ \t]+/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function extractDocumentSection(documentText, heading) {
  const document = normalizeText(documentText);
  if (!document) return "";

  const escaped = heading.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const headerPattern = new RegExp(
    `(?:^|\\n)${escaped}:?\\s*\\n([\\s\\S]*?)(?=\\n[A-Z][A-Z /&-]{2,}:?\\s*\\n|$)`,
    "i",
  );
  const match = document.match(headerPattern);
  return normalizeText(match?.[1]);
}

function firstSentences(text, maximumSentences = 4, maximumCharacters = 720) {
  const normalized = normalizeText(text).replace(/\n+/g, " ");
  if (!normalized) return "";

  const sentences = normalized.match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [normalized];
  let result = "";

  for (const sentence of sentences.slice(0, maximumSentences)) {
    const candidate = `${result} ${sentence.trim()}`.trim();
    if (candidate.length > maximumCharacters && result) break;
    result = candidate;
  }

  return result.slice(0, maximumCharacters).trim();
}

function getQrFallback(item) {
  const sections = Array.isArray(item?.qr_basic_info?.sections)
    ? item.qr_basic_info.sections
    : [];

  return firstSentences(
    sections
      .slice(0, 2)
      .map((section) => section?.text)
      .filter(Boolean)
      .join(" "),
  );
}

function buildGroundedPrototypeAnswer(item, question) {
  const loweredQuestion = String(question || "").toLowerCase();
  const matchedRule = SECTION_RULES.find((rule) =>
    rule.keywords.some((keyword) => loweredQuestion.includes(keyword)),
  );

  const headings = matchedRule?.headings || ["OVERVIEW"];
  let selectedText = "";

  for (const heading of headings) {
    selectedText = extractDocumentSection(item?.full_document, heading);
    if (selectedText) break;
  }

  if (!selectedText) {
    selectedText = extractDocumentSection(item?.full_document, "OVERVIEW");
  }

  const answer = firstSentences(selectedText) || getQrFallback(item);

  return answer || "I don't have that detail available for this item.";
}

export function normalizeInformationResult(rawResult, item, transcript) {
  const grounded = rawResult?.grounded === true;

  return {
    request_id: rawResult?.request_id || null,
    interaction_id: rawResult?.interaction_id ?? null,
    question: rawResult?.question || transcript,
    answer:
      rawResult?.answer ||
      rawResult?.response ||
      rawResult?.message ||
      "I don't have that detail available for this item.",
    item,
    grounded,
    grounding_status:
      rawResult?.grounding_status || (grounded ? "grounded" : "not_in_document"),
    source_label:
      rawResult?.source_label ||
      (grounded
        ? "Grounded in the museum item document"
        : "Requested detail not found in the museum item document"),
    model_used: rawResult?.model_used || null,
    response_latency_ms:
      Number.isFinite(Number(rawResult?.response_latency_ms))
        ? Number(rawResult.response_latency_ms)
        : null,
    is_mock: Boolean(rawResult?.is_mock),
  };
}

export async function getInformationAnswer({
  transcript,
  item,
  requestId = null,
  resolutionMethod = null,
}) {
  const mode = (import.meta.env.VITE_RAG_MODE || "live").toLowerCase();

  if (mode === "mock") {
    await delay(850);
    return normalizeInformationResult(
      {
        question: transcript,
        answer: buildGroundedPrototypeAnswer(item, transcript),
        grounded: true,
        grounding_status: "grounded",
        source_label: "Prototype answer grounded in the museum document",
        is_mock: true,
      },
      item,
      transcript,
    );
  }

  const response = await api.post(
    API_ENDPOINTS.queryInformation,
    {
      session_id: getSessionId(),
      request_id: requestId,
      transcript,
      item_id: item.item_id,
      resolution_method: resolutionMethod,
    },
    { timeout: 60000 },
  );

  return normalizeInformationResult(response.data, item, transcript);
}
