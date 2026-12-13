import { BrowserQRCodeReader } from "@zxing/browser";
import {
  Camera,
  ImagePlus,
  LockKeyhole,
  RefreshCw,
  ScanLine,
  X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  acquireCameraWithRetry,
  releaseActiveCamera,
  stopDetachedStream,
} from "../services/camera_session.js";
import "./qr_scanner_screen.css";

const SCANNER_OPTIONS = {
  delayBetweenScanAttempts: 180,
  delayBetweenScanSuccess: 800,
};

function getCameraMessage(error) {
  const name = error?.name || "";

  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return "Camera permission was denied. Allow camera access in your browser settings, then try again.";
  }

  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return "No camera was found on this device.";
  }

  if (["NotReadableError", "TrackStartError", "AbortError"].includes(name)) {
    return "The camera could not be reopened. Wait a moment, close any other camera tab, then try again.";
  }

  if (name === "OverconstrainedError" || name === "ConstraintNotSatisfiedError") {
    return "The selected camera could not use the requested settings. Try the camera again.";
  }

  return "The live camera could not start. You can try again or choose a QR image from your device.";
}

function clearVideoElement(videoElement) {
  if (!videoElement) return;

  const stream = videoElement.srcObject;
  if (stream instanceof MediaStream) {
    stopDetachedStream(stream);
  }

  try {
    videoElement.pause();
  } catch {
    // Some browsers throw if playback never started.
  }

  videoElement.srcObject = null;
  videoElement.removeAttribute("src");
  videoElement.load?.();
}

export default function QrScannerScreen({ mode = "info", onCancel, onDetected }) {
  const isLocationMode = mode === "location";
  const videoRef = useRef(null);
  const controlsRef = useRef(null);
  const readerRef = useRef(null);
  const cameraLeaseRef = useRef(null);
  const handledRef = useRef(false);
  const sessionRef = useRef(0);
  const onDetectedRef = useRef(onDetected);
  const [cameraState, setCameraState] = useState("starting");
  const [cameraMessage, setCameraMessage] = useState("");
  const [fileBusy, setFileBusy] = useState(false);
  const [cameraAttempt, setCameraAttempt] = useState(0);

  useEffect(() => {
    onDetectedRef.current = onDetected;
  }, [onDetected]);

  const stopCamera = useCallback(async (settleMilliseconds = 220) => {
    const controls = controlsRef.current;
    controlsRef.current = null;

    try {
      controls?.stop();
    } catch (error) {
      console.warn("Could not stop QR scanner controls cleanly.", error);
    }

    const lease = cameraLeaseRef.current;
    cameraLeaseRef.current = null;
    await lease?.release?.(settleMilliseconds);

    clearVideoElement(videoRef.current);
    readerRef.current = null;
  }, []);

  const completeScan = useCallback(
    async (value) => {
      if (handledRef.current) return;

      handledRef.current = true;
      await stopCamera(260);

      try {
        await onDetectedRef.current(value);
      } catch (error) {
        handledRef.current = false;
        throw error;
      }
    },
    [stopCamera],
  );

  useEffect(() => {
    let disposed = false;
    const sessionId = sessionRef.current + 1;
    sessionRef.current = sessionId;
    handledRef.current = false;

    setCameraState("starting");
    setCameraMessage("");

    async function startCamera() {
      if (disposed || sessionRef.current !== sessionId) return;

      if (!navigator.mediaDevices?.getUserMedia) {
        setCameraState("unavailable");
        setCameraMessage(
          "Camera access is unavailable in this browser. Choose a QR image instead.",
        );
        return;
      }

      const isLocalhost = ["localhost", "127.0.0.1"].includes(
        window.location.hostname,
      );

      if (!window.isSecureContext && !isLocalhost) {
        setCameraState("insecure");
        setCameraMessage(
          "Live camera scanning requires HTTPS on a phone. Choose a QR image for now, or open the app through an HTTPS address.",
        );
        return;
      }

      try {
        // Release any scanner stream that Chrome has not finished detaching yet.
        await releaseActiveCamera(360);
        if (disposed || sessionRef.current !== sessionId) return;

        const cameraLease = await acquireCameraWithRetry({
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        });
        cameraLeaseRef.current = cameraLease;

        if (disposed || sessionRef.current !== sessionId) {
          await cameraLease.release(220);
          return;
        }

        const reader = new BrowserQRCodeReader(undefined, SCANNER_OPTIONS);
        readerRef.current = reader;

        const controls = await reader.decodeFromStream(
          cameraLease.stream,
          videoRef.current,
          (result) => {
            const value = result?.getText();
            if (value) {
              completeScan(value).catch((error) => {
                console.error("QR result could not be processed.", error);
              });
            }
          },
        );

        if (disposed || sessionRef.current !== sessionId) {
          try {
            controls.stop();
          } finally {
            await cameraLease.release(220);
            clearVideoElement(videoRef.current);
          }
          return;
        }

        controlsRef.current = controls;
        setCameraState("active");
      } catch (error) {
        console.error("QR camera failed to start.", error);
        await stopCamera(320);

        if (!disposed && sessionRef.current === sessionId) {
          setCameraState("error");
          setCameraMessage(getCameraMessage(error));
        }
      }
    }

    // A short delay avoids StrictMode's development-only test mount competing
    // with the real hardware request.
    const startTimer = window.setTimeout(startCamera, 220);

    const releaseOnHidden = () => {
      if (document.hidden) void stopCamera(180);
    };
    document.addEventListener("visibilitychange", releaseOnHidden);

    return () => {
      disposed = true;
      window.clearTimeout(startTimer);
      document.removeEventListener("visibilitychange", releaseOnHidden);

      if (sessionRef.current === sessionId) {
        sessionRef.current += 1;
      }

      void stopCamera(260);
    };
  }, [cameraAttempt, completeScan, mode, stopCamera]);

  async function handleFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    setFileBusy(true);
    setCameraMessage("");
    await stopCamera(180);

    const imageUrl = URL.createObjectURL(file);
    const imageReader = new BrowserQRCodeReader();

    try {
      const result = await imageReader.decodeFromImageUrl(imageUrl);
      await completeScan(result.getText());
    } catch (error) {
      console.error("Could not read QR image.", error);
      handledRef.current = false;
      setCameraState("error");
      setCameraMessage(
        "No readable QR code was found in that image. Try a clearer image with the complete code visible.",
      );
    } finally {
      URL.revokeObjectURL(imageUrl);
      setFileBusy(false);
    }
  }

  async function restartCamera() {
    handledRef.current = false;
    setCameraState("starting");
    setCameraMessage("");
    await stopCamera(520);
    setCameraAttempt((attempt) => attempt + 1);
  }

  async function cancel() {
    await stopCamera(300);
    onCancel();
  }

  return (
    <section className="qr-scanner-screen">
      <div className="scanner-heading">
        <div>
          <p className="screen-kicker">
            {isLocationMode ? "Current location" : "Museum information"}
          </p>
          <h1>{isLocationMode ? "Scan your location" : "Scan an item QR"}</h1>
        </div>
        <button type="button" onClick={cancel} aria-label="Cancel scanning">
          <X aria-hidden="true" />
        </button>
      </div>

      <div className={`camera-preview camera-preview--${cameraState}`}>
        <video
          ref={videoRef}
          muted
          playsInline
          autoPlay
          disablePictureInPicture
          aria-label="Live QR camera preview"
        />

        <div className="camera-preview-overlay" aria-hidden="true">
          <span className="scan-corner scan-corner--one" />
          <span className="scan-corner scan-corner--two" />
          <span className="scan-corner scan-corner--three" />
          <span className="scan-corner scan-corner--four" />
        </div>

        {cameraState !== "active" && (
          <div className="camera-preview-status">
            {cameraState === "insecure" ? <LockKeyhole /> : <Camera />}
            <strong>
              {cameraState === "starting"
                ? "Starting camera…"
                : "Camera unavailable"}
            </strong>
            {cameraMessage && <p>{cameraMessage}</p>}
            {cameraState === "error" && (
              <button type="button" onClick={restartCamera}>
                <RefreshCw aria-hidden="true" />
                Try camera again
              </button>
            )}
          </div>
        )}

        {cameraState === "active" && (
          <span className="camera-live-badge">Live camera</span>
        )}
      </div>

      <div className="scanner-instruction">
        <ScanLine aria-hidden="true" />
        <p>
          {isLocationMode
            ? "Point the camera at a nearby artifact or hall QR to set the route starting point."
            : "Point the camera at an artifact or hall QR to open its basic information."}
        </p>
      </div>

      <label className={`qr-file-button ${fileBusy ? "is-busy" : ""}`}>
        <ImagePlus aria-hidden="true" />
        <span>{fileBusy ? "Reading image…" : "Choose a QR image"}</span>
        <input
          type="file"
          accept="image/*"
          onChange={handleFile}
          disabled={fileBusy}
        />
      </label>
    </section>
  );
}
