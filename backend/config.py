"""Environment-backed settings for the Smart Museum Assistant backend."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent
PipelineMode = Literal["disabled", "mock", "live"]


class Settings(BaseSettings):
    """Application settings loaded from the private ``backend/.env`` file."""

    APP_NAME: str = "Smart Museum Assistant Kiosk API"
    APP_VERSION: str = "2.10.0"
    API_CONTRACT_VERSION: str = "1.7"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str | None = None

    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    SPEECH_PIPELINE_MODE: PipelineMode = "disabled"
    QUERY_PIPELINE_MODE: PipelineMode = "live"
    RAG_PIPELINE_MODE: PipelineMode = "disabled"
    INTERACTION_LOGGING_MODE: PipelineMode = "disabled"

    # Mission 3.8 logging/privacy controls. Audio files are never persisted.
    LOG_TRANSCRIPTS: bool = True
    LOG_RESPONSE_TEXT: bool = True
    LOG_AUDIO_FILES: bool = False
    EVALUATION_SUMMARY_ENABLED: bool = True

    # Mission 3.9 final hardening and readiness controls.
    READINESS_EXPECTED_MUSEUM_ITEMS: int = 31
    READINESS_EXPECTED_MAP_NODES: int = 80
    READINESS_EXPECTED_MAP_EDGES: int = 85
    READINESS_EXPECTED_PRECOMPUTED_PATHS: int = 1271
    READINESS_EXPECTED_CURRENT_LOCATIONS: int = 31
    READINESS_EXPECTED_DESTINATIONS: int = 42
    READINESS_DATABASE_TIMEOUT_SECONDS: float = Field(default=5.0, ge=1.0, le=30.0)

    SPEECH_WARMUP_ENABLED: bool = False
    SPEECH_WARMUP_TIMEOUT_SECONDS: float = Field(default=300.0, ge=10.0, le=900.0)
    SPEECH_WARMUP_ON_STARTUP: bool = True

    STALE_INTERACTION_MINUTES: int = Field(default=15, ge=1, le=1440)
    SESSION_EXPIRY_MINUTES: int = Field(default=60, ge=5, le=10080)
    FINALIZE_STALE_ON_STARTUP: bool = True

    CLEAN_TEMP_AUDIO_ON_STARTUP: bool = True
    TEMP_AUDIO_MAX_AGE_MINUTES: int = Field(default=60, ge=1, le=1440)

    # Controlled RAG.
    RAG_PROVIDER: Literal["groq"] = "groq"
    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str | None = None
    RAG_MODEL: str = "llama-3.3-70b-versatile"
    RAG_TIMEOUT_SECONDS: float = Field(default=20.0, ge=1.0, le=120.0)
    RAG_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    RAG_FORMAT_RETRIES: int = Field(default=1, ge=0, le=2)
    RAG_GROUNDING_RETRIES: int = Field(default=2, ge=0, le=2)
    RAG_MAX_OUTPUT_TOKENS: int = Field(default=350, ge=64, le=2000)
    RAG_TEMPERATURE: float = Field(default=0.2, ge=0.0, le=2.0)
    RAG_MAX_DOCUMENT_CHARS: int = Field(default=25000, ge=1000, le=200000)
    RAG_MAX_ANSWER_WORDS: int = Field(default=120, ge=20, le=300)

    # Speech runtime. Model imports are lazy and live in requirements_ml.txt.
    SPEECH_PROVIDER: Literal["museum_asr_bundle"] = "museum_asr_bundle"
    SPEECH_MODEL_BUNDLE_DIR: str = str(BACKEND_DIR / "adapters" / "museum_asr")
    SPEECH_TEMP_DIR: str = str(BACKEND_DIR / "tmp" / "audio")
    SPEECH_FFMPEG_PATH: str = "ffmpeg"
    # Separate devices let the lightweight accent classifier stay on CPU while
    # Whisper uses CUDA. SPEECH_INFERENCE_DEVICE remains as a legacy fallback.
    SPEECH_INFERENCE_DEVICE: Literal["auto", "cpu", "cuda"] = "auto"
    SPEECH_CLASSIFIER_DEVICE: Literal["auto", "cpu", "cuda"] = "cpu"
    SPEECH_ASR_DEVICE: Literal["auto", "cpu", "cuda"] = "auto"
    SPEECH_GENERAL_MODEL_SOURCE: Literal["settings", "bundle"] = "settings"
    SPEECH_LOCAL_FILES_ONLY: bool = False
    SPEECH_INFERENCE_TIMEOUT_SECONDS: float = Field(default=90.0, ge=5.0, le=300.0)
    SPEECH_MAX_NEW_TOKENS: int = Field(default=128, ge=16, le=512)
    SPEECH_LANGUAGE: str = "english"
    SPEECH_TASK: str = "transcribe"
    SPEECH_DOMAIN_PROMPT_ENABLED: bool = False
    SPEECH_DOMAIN_PROMPT_FILE: str = str(
        BACKEND_DIR / "data" / "speech" / "museum_vocabulary.txt"
    )
    SPEECH_DOMAIN_PROMPT_MAX_TOKENS: int = Field(default=180, ge=16, le=220)
    GENERAL_ASR_MODEL_ID: str = "openai/whisper-small"
    GENERAL_ASR_MODEL_REVISION: str | None = None

    # Accent classification may remain visible in Accent Preview while routing
    # stays disabled. Adapter routing additionally requires an approved bundle.
    ACCENT_CLASSIFICATION_ENABLED: bool = True
    ACCENT_ROUTING_ENABLED: bool = False
    ACCENT_CONFIDENCE_THRESHOLD: float = Field(default=0.70, ge=0.0, le=1.0)
    ACCENT_OTHER_LABEL: str = "other"
    ACCENT_ROUTABLE_LABELS: str = (
        "arabic_english,indian_english,chinese_english"
    )

    MIN_AUDIO_LENGTH_SECONDS: float = Field(default=0.5, ge=0.1, le=10.0)
    MAX_AUDIO_LENGTH_SECONDS: int = Field(default=30, ge=1, le=120)
    MAX_AUDIO_SIZE_MB: int = Field(default=15, ge=1, le=100)
    AUDIO_SAMPLE_RATE: int = 16000
    AUDIO_CONVERSION_TIMEOUT_SECONDS: float = Field(default=30.0, ge=2.0, le=120.0)
    ALLOWED_AUDIO_CONTENT_TYPES: str = (
        "audio/webm,audio/mp4,audio/m4a,audio/x-m4a,audio/wav,"
        "audio/x-wav,audio/ogg,application/octet-stream"
    )
    ALLOWED_AUDIO_EXTENSIONS: str = ".webm,.m4a,.mp4,.wav,.ogg"

    TRANSCRIPT_MIN_ALPHA_CHARS: int = Field(default=2, ge=1, le=20)
    TRANSCRIPT_MAX_NO_SPEECH_PROBABILITY: float = Field(default=0.65, ge=0.0, le=1.0)
    TRANSCRIPT_MIN_AVG_LOGPROB: float = Field(default=-1.2, ge=-10.0, le=0.0)

    MODELS_DIR: str = str(BACKEND_DIR / "adapters")
    INTENT_CONFIDENCE_THRESHOLD: float = Field(default=0.75, ge=0.0, le=1.0)
    INTENT_AMBIGUITY_MARGIN: float = Field(default=0.08, ge=0.0, le=0.5)
    INTENT_LLM_FALLBACK_ENABLED: bool = True
    INTENT_LLM_MODEL: str = "llama-3.3-70b-versatile"
    INTENT_LLM_TIMEOUT_SECONDS: float = Field(default=8.0, ge=1.0, le=30.0)
    INTENT_LLM_MIN_CONFIDENCE: float = Field(default=0.80, ge=0.5, le=1.0)
    TRANSCRIPT_RELIABILITY_ENABLED: bool = True
    ENTITY_FUZZY_THRESHOLD: float = Field(default=0.80, ge=0.0, le=1.0)
    ENTITY_AMBIGUITY_MARGIN: float = Field(default=0.025, ge=0.0, le=0.25)

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def allowed_audio_content_types(self) -> set[str]:
        return {
            value.strip().lower()
            for value in self.ALLOWED_AUDIO_CONTENT_TYPES.split(",")
            if value.strip()
        }

    @property
    def allowed_audio_extensions(self) -> set[str]:
        return {
            value.strip().lower()
            for value in self.ALLOWED_AUDIO_EXTENSIONS.split(",")
            if value.strip()
        }

    @property
    def accent_routable_labels(self) -> tuple[str, ...]:
        return tuple(
            value.strip()
            for value in self.ACCENT_ROUTABLE_LABELS.split(",")
            if value.strip()
        )

    @property
    def speech_model_bundle_path(self) -> Path:
        return Path(self.SPEECH_MODEL_BUNDLE_DIR).expanduser().resolve()

    @property
    def speech_temp_path(self) -> Path:
        return Path(self.SPEECH_TEMP_DIR).expanduser().resolve()

    @property
    def speech_domain_prompt_path(self) -> Path:
        return Path(self.SPEECH_DOMAIN_PROMPT_FILE).expanduser().resolve()


settings = Settings()
