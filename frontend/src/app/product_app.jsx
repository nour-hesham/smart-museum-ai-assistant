import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { API_ENDPOINTS } from "../contracts/api_contracts.js";
import AppShell from "../components/layout/app_shell.jsx";
import AccentPreviewScreen from "../screens/accent_preview_screen.jsx";
import ClarificationScreen from "../screens/clarification_screen.jsx";
import ErrorScreen from "../screens/error_screen.jsx";
import HomeScreen from "../screens/home_screen.jsx";
import ListeningScreen from "../screens/listening_screen.jsx";
import MapScreen from "../screens/map_screen.jsx";
import ProcessingScreen from "../screens/processing_screen.jsx";
import QrBasicInfoScreen from "../screens/qr_basic_info_screen.jsx";
import QrScannerScreen from "../screens/qr_scanner_screen.jsx";
import RagInfoScreen from "../screens/rag_info_screen.jsx";
import { getApiErrorMessage } from "../services/api_error.js";
import { getInformationAnswer } from "../services/information_service.js";
import { getNavigationRoute } from "../services/navigation_service.js";
import { resolveEntityForIntent } from "../services/query_service.js";
import { processVoiceQuery } from "../services/speech_service.js";
import {
  endSessionState,
  finalizeInteraction,
  finalizeInteractionOnPageHide,
  getApplicationReadiness,
  syncSessionState,
} from "../services/session_service.js";
import { normalizeItemMapNode, parseItemIdFromQr } from "../utils/qr.js";
import useSessionStorageState from "./use_session_storage_state.js";

const SCREENS = {
  HOME: "home",
  MAP: "map",
  LISTENING: "listening",
  ACCENT_PREVIEW: "accent-preview",
  SCANNER: "scanner",
  PROCESSING: "processing",
  QR_INFO: "qr-info",
  RAG_INFO: "rag-info",
  CLARIFICATION: "clarification",
  ERROR: "error",
};

const DEFAULT_PROCESSING = {
  title: "Processing…",
  message: "Please wait a moment.",
};

const QUALITY_MESSAGES = {
  empty_transcript: "We could not hear a clear sentence. Please speak again.",
  insufficient_speech_content: "The recording did not contain enough speech. Please try again.",
  repeated_characters: "The transcript was not reliable. Please record the request again.",
  repeated_words: "The transcript repeated the same words. Please speak again.",
  no_speech_detected: "No clear speech was detected. Please move closer to the microphone and try again.",
  low_asr_confidence: "The recording was not clear enough to transcribe reliably. Please speak again.",
};

function qualityErrorMessage(reason) {
  return QUALITY_MESSAGES[reason] ||
    "The transcript quality was too low. Please speak again.";
}

function createDestinationFromRoute(route) {
  if (!route?.to_node_key) return null;

  return {
    node_key: route.to_node_key,
    label: route.to_label || "Destination",
    item_id: route.to_item_id || null,
  };
}

export default function ProductApp() {
  const [screen, setScreen] = useState(SCREENS.HOME);
  const [scannerMode, setScannerMode] = useState("info");
  const [scannerReturnScreen, setScannerReturnScreen] = useState(SCREENS.HOME);
  const [scannerContinuation, setScannerContinuation] = useState(null);
  const [processing, setProcessing] = useState(DEFAULT_PROCESSING);
  const [scannedItem, setScannedItem] = useState(null);
  const [scannedItemNode, setScannedItemNode] = useState(null);
  const [voicePreview, setVoicePreview] = useState(null);
  const [ragResult, setRagResult] = useState(null);
  const [routeResult, setRouteResult] = useState(null);
  const [pendingRouteRequest, setPendingRouteRequest] = useState(null);
  const [errorState, setErrorState] = useState(null);
  const [notice, setNotice] = useState("");
  const [isOnline, setIsOnline] = useState(() => navigator.onLine);
  const initialQrHandled = useRef(false);
  const noticeTimerRef = useRef(null);

  const [currentLocation, setCurrentLocation] = useSessionStorageState(
    "gem.currentLocation",
    null,
  );
  const [contentContextItem, setContentContextItem] = useSessionStorageState(
    "gem.contentContextItem",
    null,
  );

  function flashNotice(message) {
    if (noticeTimerRef.current) window.clearTimeout(noticeTimerRef.current);
    setNotice(message);
    noticeTimerRef.current = window.setTimeout(() => setNotice(""), 3500);
  }

  function clearScannerState() {
    setScannerContinuation(null);
    setScannerReturnScreen(SCREENS.HOME);
  }

  function goHome() {
    void finalizeActiveRequest("cancelled", {
      fallbackType: "visitor_left_request",
      metadata: { source: "home" },
    });
    setNotice("");
    setErrorState(null);
    setRouteResult(null);
    setPendingRouteRequest(null);
    clearScannerState();
    setScreen(SCREENS.HOME);
  }

  function openMap() {
    void finalizeActiveRequest("cancelled", {
      fallbackType: "visitor_left_request",
      metadata: { source: "map" },
    });
    setNotice("");
    setErrorState(null);
    setRouteResult(null);
    setPendingRouteRequest(null);
    clearScannerState();
    setScreen(SCREENS.MAP);
  }

  function openListening() {
    void finalizeActiveRequest("cancelled", {
      fallbackType: "new_voice_request",
      metadata: { source: "tap_to_speak" },
    });
    setNotice("");
    setErrorState(null);
    clearScannerState();
    setScreen(SCREENS.LISTENING);
  }

  function openScanner(
    mode = "info",
    returnScreen = screen,
    continuation = null,
  ) {
    void finalizeActiveRequest("cancelled", {
      fallbackType: "visitor_left_request",
      metadata: { source: "scanner" },
    });
    setNotice("");
    setErrorState(null);
    setScannerMode(mode);
    setScannerReturnScreen(returnScreen);
    setScannerContinuation(continuation);
    setScreen(SCREENS.SCANNER);
  }

  function cancelScanner() {
    const returnScreen = scannerReturnScreen || SCREENS.HOME;
    clearScannerState();
    setScreen(returnScreen);
  }

  async function finalizeActiveRequest(status = "cancelled", options = {}) {
    const requestId = voicePreview?.request_id;
    if (!requestId) return;
    await finalizeInteraction({
      requestId,
      status,
      errorCode: options.errorCode || null,
      fallbackType: options.fallbackType || null,
      metadata: options.metadata || {},
    });
  }

  function speakAgainFromRequest() {
    void finalizeActiveRequest("cancelled", {
      fallbackType: "visitor_retry",
      metadata: { source: screen },
    });
    openListening();
  }

  function goHomeFromRequest() {
    void finalizeActiveRequest("cancelled", {
      fallbackType: "visitor_cancelled",
      metadata: { source: screen },
    });
    goHome();
  }

  function getEffectiveContentContextItem() {
    if (contentContextItem?.item_id) return contentContextItem;

    if (voicePreview?.entity?.item_id) {
      return {
        item_id: voicePreview.entity.item_id,
        name: voicePreview.entity.label || voicePreview.entity.item_id,
        item_type: voicePreview.entity.entity_type || "artifact",
      };
    }

    if (scannedItem?.item_id) {
      return {
        item_id: scannedItem.item_id,
        name: scannedItem.name,
        item_type: scannedItem.item_type,
      };
    }

    return null;
  }

  async function handleVoiceRecording({
    audioBlob,
    durationSeconds,
    testScenario,
  }) {
    setProcessing({
      title: "Understanding your request…",
      message:
        "Analyzing the recording, accent, transcript, intent, and museum entity.",
    });
    setScreen(SCREENS.PROCESSING);

    try {
      const effectiveContentContextItem = getEffectiveContentContextItem();
      const preview = await processVoiceQuery({
        audioBlob,
        durationSeconds,
        testScenario,
        currentLocation,
        contentContextItem: effectiveContentContextItem,
      });

      if (!preview.quality_ok) {
        const qualityError = new Error(
          qualityErrorMessage(preview.quality_reason),
        );
        qualityError.code = preview.quality_reason || "LOW_TRANSCRIPT_QUALITY";
        throw qualityError;
      }

      if (
        preview?.intent?.name === "information" &&
        preview?.entity?.item_id
      ) {
        setContentContextItem({
          item_id: preview.entity.item_id,
          name: preview.entity.label || preview.entity.item_id,
          item_type: preview.entity.entity_type || "artifact",
        });
      }

      setVoicePreview(preview);
      setScreen(SCREENS.ACCENT_PREVIEW);
    } catch (requestError) {
      console.error("Voice processing failed.", requestError);
      setErrorState({
        title: "Voice request could not be processed",
        message: getApiErrorMessage(
          requestError,
          "The audio or query could not be processed. Please speak again.",
        ),
        retryKind: "speech",
      });
      setScreen(SCREENS.ERROR);
    }
  }

  async function openInformationResult() {
    const itemId = voicePreview?.entity?.item_id;

    if (!itemId) {
      setScreen(SCREENS.CLARIFICATION);
      return;
    }

    setProcessing({
      title: "Preparing information…",
      message: "Retrieving the museum document and preparing a grounded answer.",
    });
    setScreen(SCREENS.PROCESSING);

    try {
      const { item } = await fetchItemAndNode(itemId);
      setContentContextItem({
        item_id: item.item_id,
        name: item.name,
        item_type: item.item_type,
      });

      const result = await getInformationAnswer({
        transcript: voicePreview.transcript,
        item,
        requestId: voicePreview.request_id,
        resolutionMethod: voicePreview.entity?.resolution_method || null,
      });

      setRagResult(result);
      setScreen(SCREENS.RAG_INFO);
    } catch (requestError) {
      console.error("Information response failed.", requestError);
      setErrorState({
        title: "Information could not be prepared",
        message: getApiErrorMessage(
          requestError,
          "The museum information could not be loaded. Please try again.",
        ),
        retryKind: "information",
      });
      setScreen(SCREENS.ERROR);
    }
  }

  async function resolveDestinationNodeKey(entity) {
    if (entity?.node_key) return entity.node_key;

    if (entity?.item_id) {
      const { mapNode } = await fetchItemAndNode(entity.item_id);
      if (mapNode?.can_be_destination) return mapNode.node_key;
    }

    throw new Error(
      "The destination could not be matched to a museum map location. Please say its name again.",
    );
  }

  async function buildRouteForLocation({
    location,
    destination,
    isLocationUpdate = false,
  }) {
    if (!location?.item_id || !location?.node_key) {
      setErrorState({
        title: "Current location is not valid",
        message:
          "Scan a nearby artifact or hall QR again so the route can use a valid starting point.",
        retryKind: "location",
      });
      setScreen(SCREENS.ERROR);
      return;
    }

    if (!destination) {
      setErrorState({
        title: "Destination not identified",
        message:
          "Please speak again and clearly say the artifact, hall, or facility you want to reach.",
        retryKind: "speech",
      });
      setScreen(SCREENS.ERROR);
      return;
    }

    const request = { location, destination, isLocationUpdate };
    setPendingRouteRequest(request);
    setProcessing({
      title: isLocationUpdate ? "Updating your route…" : "Building your route…",
      message: isLocationUpdate
        ? "Using your new starting location to retrieve the updated verified path."
        : "Retrieving the verified precomputed path from your location to the destination.",
    });
    setScreen(SCREENS.PROCESSING);

    try {
      const toNodeKey = await resolveDestinationNodeKey(destination);
      const route = await getNavigationRoute({
        fromItemId: location.item_id,
        toNodeKey,
        requestId: voicePreview?.request_id || routeResult?.request_id || null,
      });

      setRouteResult(route);
      setPendingRouteRequest(null);
      setScreen(SCREENS.MAP);
    } catch (requestError) {
      console.error("Directions response failed.", requestError);
      const status = requestError.response?.status;
      const offlineMessage = !navigator.onLine
        ? "The network connection is unavailable. Reconnect, then retry the route."
        : null;

      setErrorState({
        title:
          status === 404 ? "Route not available" : "Route could not be prepared",
        message:
          offlineMessage ||
          getApiErrorMessage(
            requestError,
            "The route could not be loaded. Please try again.",
          ),
        retryKind: "route",
      });
      setScreen(SCREENS.ERROR);
    }
  }

  async function openDirectionsResult() {
    if (!currentLocation) {
      openScanner("location", SCREENS.ACCENT_PREVIEW, {
        type: "return-accent-preview",
      });
      return;
    }

    await buildRouteForLocation({
      location: currentLocation,
      destination: voicePreview?.entity,
      isLocationUpdate: false,
    });
  }

  function openRouteLocationScanner() {
    const destination = createDestinationFromRoute(routeResult);

    if (!destination) {
      setErrorState({
        title: "Destination is no longer available",
        message:
          "Please speak again and request the destination before changing the starting location.",
        retryKind: "speech",
      });
      setScreen(SCREENS.ERROR);
      return;
    }

    openScanner("location", SCREENS.MAP, {
      type: "rebuild-route",
      destination,
    });
  }

  function continueFromAccentPreview() {
    if (
      voicePreview?.needs_clarification &&
      voicePreview?.clarification_type === "transcript"
    ) {
      openListening();
      return;
    }

    if (voicePreview?.needs_clarification) {
      setScreen(SCREENS.CLARIFICATION);
      return;
    }

    const intent = voicePreview?.intent?.name;

    if (intent === "map" || intent === "map_only") {
      openMap();
      return;
    }

    if (intent === "directions") {
      void openDirectionsResult();
      return;
    }

    if (intent === "information") {
      void openInformationResult();
      return;
    }

    flashNotice("Please speak again so the request can be classified clearly.");
  }

  async function handleIntentClarification(intentName) {
    if (!voicePreview) return;

    if (intentName === "map" || intentName === "map_only") {
      setVoicePreview({
        ...voicePreview,
        status: "resolved",
        needs_clarification: false,
        clarification_type: null,
        clarification_message: null,
        intent: {
          name: "map",
          confidence: 1,
          method: "visitor_confirmation",
          matched_signals: ["visitor_confirmation"],
        },
        intent_candidates: [],
        entity: null,
        entity_candidates: [],
      });
      setScreen(SCREENS.ACCENT_PREVIEW);
      return;
    }

    setProcessing({
      title: "Checking your selection…",
      message: "Resolving the museum item using the action you selected.",
    });
    setScreen(SCREENS.PROCESSING);

    try {
      const resolution = await resolveEntityForIntent({
        transcript: voicePreview.transcript,
        intentName,
        requestId: voicePreview.request_id,
        currentLocation,
        contentContextItem,
      });

      const selectedIntent = {
        name: intentName,
        confidence: 1,
        method: "visitor_confirmation",
        matched_signals: ["visitor_confirmation"],
      };

      if (resolution.needs_clarification) {
        setVoicePreview({
          ...voicePreview,
          status: "clarification",
          intent: selectedIntent,
          intent_candidates: [],
          entity: null,
          entity_candidates: resolution.candidates,
          needs_clarification: true,
          clarification_type: "entity",
          clarification_message: resolution.clarification_message,
          normalized_query: resolution.normalized_query,
        });
        setScreen(SCREENS.CLARIFICATION);
        return;
      }

      setVoicePreview({
        ...voicePreview,
        status: "resolved",
        intent: selectedIntent,
        intent_candidates: [],
        entity: resolution.entity,
        entity_candidates: [],
        needs_clarification: false,
        clarification_type: null,
        clarification_message: null,
        normalized_query: resolution.normalized_query,
      });
      setScreen(SCREENS.ACCENT_PREVIEW);
    } catch (requestError) {
      console.error("Clarification resolution failed.", requestError);
      setErrorState({
        title: "Your selection could not be checked",
        message: getApiErrorMessage(
          requestError,
          "The selected request could not be resolved. Please speak again.",
        ),
        retryKind: "speech",
      });
      setScreen(SCREENS.ERROR);
    }
  }

  function handleEntityClarification(entity) {
    if (!voicePreview || !entity) return;

    setVoicePreview({
      ...voicePreview,
      status: "resolved",
      entity: {
        ...entity,
        resolution_method: "visitor_confirmation",
        confidence: 1,
      },
      entity_candidates: [],
      needs_clarification: false,
      clarification_type: null,
      clarification_message: null,
    });
    setScreen(SCREENS.ACCENT_PREVIEW);
  }

  async function fetchItemAndNode(itemId) {
    const itemResponse = await api.get(API_ENDPOINTS.item(itemId));
    const item = itemResponse.data;

    let mapNode = null;
    try {
      const mapNodeResponse = await api.get(
        API_ENDPOINTS.itemMapNode(itemId),
      );
      mapNode = normalizeItemMapNode(mapNodeResponse.data);
    } catch (requestError) {
      if (requestError.response?.status !== 404) throw requestError;
    }

    return { item, mapNode };
  }

  function showQrError(requestError, retryMode) {
    const status = requestError.response?.status;
    const offlineMessage = !navigator.onLine
      ? "The network connection is unavailable. Reconnect, then try the QR again."
      : null;
    const message =
      requestError.userMessage ||
      offlineMessage ||
      getApiErrorMessage(
        requestError,
        status === 404
          ? "This QR code does not match an item in the museum database."
          : "The item could not be loaded. Make sure the backend is running and try again.",
      );

    setErrorState({
      title: status === 404 ? "Museum item not found" : "QR could not be opened",
      message,
      retryMode,
      retryKind: "qr",
    });
    setScreen(SCREENS.ERROR);
  }

  async function processQrValue(rawValue, mode = scannerMode) {
    const continuation = scannerContinuation;

    setProcessing({
      title: mode === "location" ? "Reading location…" : "Reading QR…",
      message:
        mode === "location"
          ? "Checking that this item can be used as your current location."
          : "Opening the basic museum information for this item.",
    });
    setScreen(SCREENS.PROCESSING);

    try {
      const itemId = parseItemIdFromQr(rawValue);
      const { item, mapNode } = await fetchItemAndNode(itemId);

      if (mode === "location") {
        if (!mapNode?.can_be_current_location) {
          const validationError = new Error();
          validationError.userMessage =
            "This QR belongs to a destination that cannot be used as a route starting point. Scan a nearby artifact or hall QR instead.";
          throw validationError;
        }

        setCurrentLocation(mapNode);
        clearScannerState();
        flashNotice(`Current location set to ${mapNode.label}.`);

        if (continuation?.type === "rebuild-route") {
          setRouteResult(null);
          await buildRouteForLocation({
            location: mapNode,
            destination: continuation.destination,
            isLocationUpdate: true,
          });
          return;
        }

        setRouteResult(null);
        setPendingRouteRequest(null);
        setScreen(
          continuation?.type === "return-accent-preview" ||
            scannerReturnScreen === SCREENS.ACCENT_PREVIEW
            ? SCREENS.ACCENT_PREVIEW
            : SCREENS.MAP,
        );
        return;
      }

      setContentContextItem({
        item_id: item.item_id,
        name: item.name,
        item_type: item.item_type,
      });
      setScannedItem(item);
      setScannedItemNode(mapNode);
      clearScannerState();
      setScreen(SCREENS.QR_INFO);
    } catch (requestError) {
      console.error("QR processing failed.", requestError);
      showQrError(requestError, mode);
    }
  }

  function useScannedItemAsLocation(node) {
    if (!node?.can_be_current_location) return;
    setCurrentLocation(node);
    setRouteResult(null);
    setPendingRouteRequest(null);
    flashNotice(`Current location set to ${node.label}.`);
  }

  function retryRoute() {
    const request =
      pendingRouteRequest ||
      (currentLocation && voicePreview?.entity
        ? {
            location: currentLocation,
            destination: voicePreview.entity,
            isLocationUpdate: false,
          }
        : null);

    if (!request) {
      openListening();
      return;
    }

    void buildRouteForLocation(request);
  }

  useEffect(() => {
    if (initialQrHandled.current) return;
    const itemId = new URLSearchParams(window.location.search).get("item");
    if (!itemId) return;

    initialQrHandled.current = true;
    processQrValue(itemId, "info").finally(() => {
      window.history.replaceState({}, "", "/");
    });
  }, []);

  useEffect(() => {
    void syncSessionState({
      currentItemId: contentContextItem?.item_id || currentLocation?.item_id || null,
      currentNodeKey: currentLocation?.node_key || null,
      status: "active",
    });
  }, [contentContextItem?.item_id, currentLocation?.item_id, currentLocation?.node_key]);

  useEffect(() => {
    const handlePageHide = () => {
      finalizeInteractionOnPageHide(voicePreview?.request_id);
      endSessionState();
    };
    window.addEventListener("pagehide", handlePageHide);
    return () => window.removeEventListener("pagehide", handlePageHide);
  }, [voicePreview?.request_id]);

  useEffect(() => {
    let active = true;
    getApplicationReadiness()
      .then((readiness) => {
        if (!active || readiness?.ready) return;
        flashNotice("Some museum services are still preparing. Core map and QR features remain available.");
      })
      .catch(() => {
        if (active) setIsOnline(navigator.onLine);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const handleOnline = () => {
      setIsOnline(true);
      flashNotice("Connection restored.");
    };
    const handleOffline = () => setIsOnline(false);

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, []);

  useEffect(
    () => () => {
      if (noticeTimerRef.current) window.clearTimeout(noticeTimerRef.current);
    },
    [],
  );

  const isFocusedScreen = [
    SCREENS.LISTENING,
    SCREENS.ACCENT_PREVIEW,
    SCREENS.SCANNER,
    SCREENS.PROCESSING,
  ].includes(screen);

  return (
    <AppShell
      onHome={goHome}
      onMap={openMap}
      onSpeak={openListening}
      onScan={() => openScanner("info", screen)}
      currentLocation={currentLocation}
      activeAction={screen === SCREENS.MAP ? "map" : null}
      showHeader={!isFocusedScreen}
      showBottomActions={!isFocusedScreen}
      isHome={screen === SCREENS.HOME}
      screenKey={screen}
      isOnline={isOnline}
    >
      {screen === SCREENS.HOME && <HomeScreen />}

      {screen === SCREENS.MAP && (
        <MapScreen
          mode={routeResult ? "route" : "overview"}
          currentLocation={currentLocation}
          route={routeResult}
          onScanLocation={
            routeResult
              ? openRouteLocationScanner
              : () =>
                  openScanner("location", SCREENS.MAP, {
                    type: "show-map",
                  })
          }
        />
      )}

      {screen === SCREENS.LISTENING && (
        <ListeningScreen onCancel={goHomeFromRequest} onDone={handleVoiceRecording} />
      )}

      {screen === SCREENS.ACCENT_PREVIEW && voicePreview && (
        <AccentPreviewScreen
          preview={voicePreview}
          currentLocation={currentLocation}
          onSpeakAgain={speakAgainFromRequest}
          onContinue={continueFromAccentPreview}
        />
      )}

      {screen === SCREENS.SCANNER && (
        <QrScannerScreen
          mode={scannerMode}
          onCancel={cancelScanner}
          onDetected={(value) => processQrValue(value, scannerMode)}
        />
      )}

      {screen === SCREENS.PROCESSING && (
        <ProcessingScreen title={processing.title} message={processing.message} />
      )}

      {screen === SCREENS.QR_INFO && scannedItem && (
        <QrBasicInfoScreen
          item={scannedItem}
          mapNode={scannedItemNode}
          currentLocation={currentLocation}
          onUseAsCurrentLocation={useScannedItemAsLocation}
        />
      )}

      {screen === SCREENS.RAG_INFO && ragResult && (
        <RagInfoScreen result={ragResult} />
      )}

      {screen === SCREENS.CLARIFICATION && (
        <ClarificationScreen
          preview={voicePreview}
          onSelectIntent={(intentName) =>
            void handleIntentClarification(intentName)
          }
          onSelectEntity={handleEntityClarification}
          onScan={() => openScanner("info", SCREENS.CLARIFICATION)}
          onSpeakAgain={speakAgainFromRequest}
        />
      )}

      {screen === SCREENS.ERROR && errorState && (
        <ErrorScreen
          title={errorState.title}
          message={errorState.message}
          retryLabel={
            errorState.retryKind === "route"
              ? "Retry Route"
              : errorState.retryKind === "location"
                ? "Scan Location Again"
                : "Try Again"
          }
          onRetry={
            errorState.retryKind === "speech"
              ? openListening
              : errorState.retryKind === "information"
                ? () => void openInformationResult()
                : errorState.retryKind === "route"
                  ? retryRoute
                  : errorState.retryKind === "location"
                    ? () =>
                        openScanner("location", SCREENS.MAP, {
                          type: "show-map",
                        })
                    : () =>
                        openScanner(
                          errorState.retryMode,
                          scannerReturnScreen,
                          scannerContinuation,
                        )
          }
          onHome={goHomeFromRequest}
        />
      )}

      {notice && (
        <div className="app-notice" role="status" aria-live="polite">
          {notice}
        </div>
      )}
    </AppShell>
  );
}
