import {
  AlertCircle,
  BookOpenText,
  Focus,
  Map as MapIcon,
  Mic,
  RotateCcw,
  Route,
  Square,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import useAudioRecorder from "../hooks/use_audio_recorder.js";
import {
  directionTestScenarioIds,
  getSpeechTestScenario,
  speechTestOptions,
} from "../services/speech_test_scenarios.js";
import "./listening_screen.css";

const TEST_OPTION_ICONS = {
  information: BookOpenText,
  information_context: Focus,
  directions: Route,
  map: MapIcon,
};

let directionScenarioCursor = 0;

function formatDuration(seconds) {
  const rounded = Math.max(0, Math.floor(seconds));
  return `00:${String(rounded).padStart(2, "0")}`;
}

function nextDirectionScenario() {
  const scenarioId =
    directionTestScenarioIds[
      directionScenarioCursor % directionTestScenarioIds.length
    ];
  directionScenarioCursor =
    (directionScenarioCursor + 1) % directionTestScenarioIds.length;
  return scenarioId;
}

export default function ListeningScreen({ onCancel, onDone }) {
  const configuredMaxDuration = Number(import.meta.env.VITE_MAX_AUDIO_SECONDS || 30);
  const maxRecordingSeconds = Number.isFinite(configuredMaxDuration)
    ? Math.max(1, Math.min(30, configuredMaxDuration))
    : 30;
  const [testScenario, setTestScenario] = useState(null);
  const autoSubmittedRef = useRef(false);
  const audioPlayerRef = useRef(null);
  const {
    status,
    isRequesting,
    isRecording,
    isStopping,
    audioBlob,
    elapsedSeconds,
    maxDurationSeconds,
    stopReason,
    error,
    startRecording,
    stopRecording,
    cancelRecording,
  } = useAudioRecorder({ maxDurationSeconds: maxRecordingSeconds });

  useEffect(() => {
    void startRecording();
  }, [startRecording]);

  useEffect(() => {
    return () => {
      const player = audioPlayerRef.current;
      if (!player) return;
      player.pause();
      player.currentTime = 0;
      audioPlayerRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (
      stopReason !== "timeout" ||
      !audioBlob ||
      autoSubmittedRef.current
    ) {
      return;
    }

    autoSubmittedRef.current = true;
    onDone({
      audioBlob,
      durationSeconds: maxDurationSeconds,
      testScenario,
    });
  }, [audioBlob, maxDurationSeconds, onDone, stopReason, testScenario]);

  function stopScenarioAudio() {
    const player = audioPlayerRef.current;
    if (!player) return;
    player.pause();
    player.currentTime = 0;
    audioPlayerRef.current = null;
  }

  async function playScenarioAudio(scenarioId) {
    const scenario = getSpeechTestScenario(scenarioId);
    if (!scenario?.audio_file || import.meta.env.VITE_SAMPLE_AUDIO_ENABLED !== "true") return;

    stopScenarioAudio();

    const baseUrl = import.meta.env.BASE_URL || "/";
    const normalizedBase = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
    const normalizedPath = scenario.audio_file.replace(/^\/+/, "");
    const player = new Audio(`${normalizedBase}${normalizedPath}`);
    player.preload = "auto";
    audioPlayerRef.current = player;

    player.addEventListener(
      "ended",
      () => {
        if (audioPlayerRef.current === player) {
          audioPlayerRef.current = null;
        }
      },
      { once: true },
    );

    try {
      await player.play();
    } catch (playbackError) {
      console.warn("Prototype query audio could not be played.", playbackError);
    }
  }

  async function handleCancel() {
    stopScenarioAudio();
    await cancelRecording();
    onCancel();
  }

  async function handleDone() {
    stopScenarioAudio();
    if (testScenario) {
      await cancelRecording();
      onDone({
        audioBlob: null,
        durationSeconds: 0,
        testScenario,
      });
      return;
    }

    const blob = await stopRecording("manual");
    if (!blob) return;

    onDone({
      audioBlob: blob,
      durationSeconds: elapsedSeconds,
      testScenario: null,
    });
  }

  async function handleRetry() {
    stopScenarioAudio();
    autoSubmittedRef.current = false;
    await cancelRecording();
    await startRecording();
  }

  function selectTestOption(optionId) {
    const scenarioId = optionId === "directions"
      ? nextDirectionScenario()
      : optionId;

    setTestScenario(scenarioId);
    void playScenarioAudio(scenarioId);
  }

  function isOptionSelected(optionId) {
    if (optionId === "directions") {
      return Boolean(testScenario?.startsWith("directions_"));
    }
    return testScenario === optionId;
  }

  const progress = Math.min(100, (elapsedSeconds / maxDurationSeconds) * 100);
  const statusText = isRequesting
    ? "Starting microphone…"
    : isStopping
      ? "Finishing recording…"
      : "Listening…";
  const canSubmitRecording = isRecording && elapsedSeconds >= 0.5 && !error;
  const canSubmit = Boolean(testScenario) || canSubmitRecording;

  return (
    <section className="listening-screen">
      <div className={`listening-icon ${isRecording ? "is-recording" : ""}`} aria-hidden="true">
        <span />
        <Mic />
      </div>

      <p className="screen-kicker">Voice query</p>
      <h1>{error ? "Microphone unavailable" : statusText}</h1>

      {!error && (
        <>
          <p>Speak clearly, then tap Done when you finish.</p>

          <div className="recording-meter" aria-label="Recording duration">
            <div className="recording-meter-copy">
              <span>{formatDuration(elapsedSeconds)}</span>
              <span>Maximum {formatDuration(maxDurationSeconds)}</span>
            </div>
            <div className="recording-progress" aria-hidden="true">
              <span style={{ width: `${progress}%` }} />
            </div>
          </div>
        </>
      )}

      {error && (
        <div className="microphone-error" role="alert">
          <AlertCircle aria-hidden="true" />
          <p>{error.message}</p>
          <div className="microphone-error-actions">
            <button type="button" onClick={handleRetry}>
              <RotateCcw aria-hidden="true" />
              Try microphone again
            </button>
          </div>
        </div>
      )}

      <div className="speech-test-panel" aria-label="Test query controls">
        <strong className="speech-test-title">Prototype query</strong>
        <div className="speech-test-options" role="group" aria-label="Test query type">
          {speechTestOptions.map((option) => {
            const OptionIcon = TEST_OPTION_ICONS[option.id];
            return (
              <button
                key={option.id}
                type="button"
                className={isOptionSelected(option.id) ? "is-selected" : ""}
                onClick={() => selectTestOption(option.id)}
                aria-pressed={isOptionSelected(option.id)}
              >
                <OptionIcon aria-hidden="true" />
                <strong>{option.label}</strong>
              </button>
            );
          })}
        </div>
      </div>

      <div className="focused-screen-actions">
        <button type="button" className="secondary-action" onClick={handleCancel}>
          <X aria-hidden="true" />
          Cancel
        </button>
        <button
          type="button"
          className="primary-action"
          onClick={handleDone}
          disabled={!canSubmit}
        >
          <Square aria-hidden="true" />
          Done
        </button>
      </div>

      <p className="recording-state" aria-live="polite">
        {testScenario && "A fixed test query is selected."}
        {!testScenario && status === "requesting" && "Waiting for microphone permission."}
        {!testScenario && status === "recording" && "Recording is active."}
        {!testScenario && status === "stopping" && "Preparing the audio file."}
      </p>
    </section>
  );
}
