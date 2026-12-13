import { useCallback, useEffect, useRef, useState } from "react";

const DEFAULT_MAX_DURATION_SECONDS = 30;

function selectSupportedMimeType() {
  if (typeof MediaRecorder === "undefined") return "";

  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
    "audio/ogg;codecs=opus",
  ];

  return candidates.find((type) => MediaRecorder.isTypeSupported?.(type)) || "";
}

function stopStream(stream) {
  stream?.getTracks?.().forEach((track) => track.stop());
}

function createRecorderError(error) {
  const name = error?.name || "MicrophoneError";
  const messages = {
    NotAllowedError:
      "Microphone permission was denied. Allow microphone access in the browser site settings, then try again.",
    SecurityError:
      "Microphone access requires localhost or HTTPS. Use the demo query on an insecure phone connection.",
    NotFoundError: "No microphone was found on this device.",
    NotReadableError:
      "The microphone is busy or unavailable. Close other apps using it and try again.",
    AbortError: "The microphone could not start. Please try again.",
  };

  const normalized = new Error(messages[name] || error?.message || "The microphone could not be opened.");
  normalized.name = name;
  return normalized;
}

export default function useAudioRecorder({
  maxDurationSeconds = DEFAULT_MAX_DURATION_SECONDS,
} = {}) {
  const mountedRef = useRef(true);
  const streamRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const startedAtRef = useRef(0);
  const discardRef = useRef(false);
  const stopPromiseRef = useRef(null);
  const stopResolverRef = useRef(null);
  const startSequenceRef = useRef(0);

  const [status, setStatus] = useState("idle");
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [audioBlob, setAudioBlob] = useState(null);
  const [mimeType, setMimeType] = useState("");
  const [stopReason, setStopReason] = useState(null);
  const [error, setError] = useState(null);

  const clearTimer = useCallback(() => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const releaseStream = useCallback(() => {
    stopStream(streamRef.current);
    streamRef.current = null;
  }, []);

  const reset = useCallback(() => {
    startSequenceRef.current += 1;
    clearTimer();
    releaseStream();
    recorderRef.current = null;
    chunksRef.current = [];
    discardRef.current = false;
    stopPromiseRef.current = null;
    stopResolverRef.current = null;
    setElapsedSeconds(0);
    setAudioBlob(null);
    setMimeType("");
    setStopReason(null);
    setError(null);
    setStatus("idle");
  }, [clearTimer, releaseStream]);

  const stopRecording = useCallback(
    async (reason = "manual") => {
      const recorder = recorderRef.current;

      if (!recorder || recorder.state === "inactive") {
        return null;
      }

      if (stopPromiseRef.current) return stopPromiseRef.current;

      setStatus("stopping");
      setStopReason(reason);
      clearTimer();

      stopPromiseRef.current = new Promise((resolve) => {
        stopResolverRef.current = resolve;
      });

      try {
        recorder.requestData?.();
        recorder.stop();
      } catch (stopError) {
        releaseStream();
        setStatus("error");
        setError(createRecorderError(stopError));
        stopResolverRef.current?.(null);
        stopResolverRef.current = null;
        stopPromiseRef.current = null;
      }

      return stopPromiseRef.current;
    },
    [clearTimer, releaseStream],
  );

  const startRecording = useCallback(async () => {
    const requestId = startSequenceRef.current + 1;
    startSequenceRef.current = requestId;
    clearTimer();
    releaseStream();
    chunksRef.current = [];
    discardRef.current = false;
    stopPromiseRef.current = null;
    stopResolverRef.current = null;
    setElapsedSeconds(0);
    setAudioBlob(null);
    setMimeType("");
    setStopReason(null);
    setError(null);
    setStatus("requesting");

    try {
      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
        const contextError = new Error(
          "Microphone access requires localhost or HTTPS. Use the demo query on this connection.",
        );
        contextError.name = "SecurityError";
        throw contextError;
      }

      if (typeof MediaRecorder === "undefined") {
        throw new Error("Audio recording is not supported by this browser.");
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
        },
        video: false,
      });

      if (!mountedRef.current || requestId !== startSequenceRef.current) {
        stopStream(stream);
        return;
      }

      streamRef.current = stream;
      const supportedMimeType = selectSupportedMimeType();
      const recorder = supportedMimeType
        ? new MediaRecorder(stream, { mimeType: supportedMimeType })
        : new MediaRecorder(stream);

      recorderRef.current = recorder;
      const actualMimeType = recorder.mimeType || supportedMimeType || "audio/webm";
      setMimeType(actualMimeType);

      recorder.ondataavailable = (event) => {
        if (event.data?.size > 0) chunksRef.current.push(event.data);
      };

      const releaseThisStream = () => {
        stopStream(stream);
        if (streamRef.current === stream) streamRef.current = null;
      };

      recorder.onerror = (event) => {
        const recorderError = createRecorderError(event.error || event);
        clearTimer();
        releaseThisStream();
        if (mountedRef.current && requestId === startSequenceRef.current) {
          setError(recorderError);
          setStatus("error");
        }
      };

      recorder.onstop = () => {
        clearTimer();
        releaseThisStream();

        const resultBlob = discardRef.current
          ? null
          : new Blob(chunksRef.current, { type: actualMimeType });

        if (mountedRef.current && requestId === startSequenceRef.current) {
          setAudioBlob(resultBlob);
          setStatus(resultBlob ? "ready" : "idle");
        }

        stopResolverRef.current?.(resultBlob);
        stopResolverRef.current = null;
        stopPromiseRef.current = null;
        if (recorderRef.current === recorder) recorderRef.current = null;
      };

      recorder.start(250);
      startedAtRef.current = performance.now();
      setStatus("recording");

      timerRef.current = window.setInterval(() => {
        const elapsed = Math.min(
          maxDurationSeconds,
          (performance.now() - startedAtRef.current) / 1000,
        );

        if (mountedRef.current) setElapsedSeconds(elapsed);

        if (elapsed >= maxDurationSeconds) {
          void stopRecording("timeout");
        }
      }, 200);
    } catch (startError) {
      clearTimer();
      releaseStream();
      if (mountedRef.current) {
        setError(createRecorderError(startError));
        setStatus("error");
      }
    }
  }, [clearTimer, maxDurationSeconds, releaseStream, stopRecording]);

  const cancelRecording = useCallback(async () => {
    startSequenceRef.current += 1;
    discardRef.current = true;
    clearTimer();

    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      try {
        recorder.stop();
      } catch {
        // Stream cleanup below is the authoritative fallback.
      }
    }

    releaseStream();
    recorderRef.current = null;
    chunksRef.current = [];
    stopPromiseRef.current = null;
    stopResolverRef.current = null;

    if (mountedRef.current) {
      setAudioBlob(null);
      setElapsedSeconds(0);
      setStopReason("cancelled");
      setStatus("idle");
    }
  }, [clearTimer, releaseStream]);

  useEffect(() => {
    mountedRef.current = true;

    return () => {
      mountedRef.current = false;
      startSequenceRef.current += 1;
      discardRef.current = true;
      clearTimer();

      const recorder = recorderRef.current;
      if (recorder && recorder.state !== "inactive") {
        try {
          recorder.stop();
        } catch {
          // The stream is still released below.
        }
      }

      releaseStream();
      recorderRef.current = null;
    };
  }, [clearTimer, releaseStream]);

  return {
    status,
    isRequesting: status === "requesting",
    isRecording: status === "recording",
    isStopping: status === "stopping",
    audioBlob,
    mimeType,
    elapsedSeconds,
    maxDurationSeconds,
    stopReason,
    error,
    startRecording,
    stopRecording,
    cancelRecording,
    reset,
  };
}
