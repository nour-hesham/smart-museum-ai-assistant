"""Lazy, device-safe Transformers/PEFT backend for Mission 2.7."""
from __future__ import annotations
import importlib
import importlib.util
import json
import logging
import sys
import threading
import wave
from pathlib import Path
from typing import Protocol

from config import settings
from core.errors import ApplicationServiceError
from .bundle import BundleStatus, validate_model_bundle
from .contracts import AccentPrediction, ASRTranscript, PreparedAudio

logger = logging.getLogger(__name__)

class SpeechModelBackend(Protocol):
    @property
    def bundle_status(self) -> BundleStatus: ...
    @property
    def available_adapters(self) -> set[str]: ...
    def classify(self, audio: PreparedAudio) -> AccentPrediction: ...
    def transcribe_general(self, audio: PreparedAudio) -> ASRTranscript: ...
    def transcribe_adapter(self, audio: PreparedAudio, accent_label: str) -> ASRTranscript: ...
    def warm_up_general(self) -> dict[str, object]: ...

class SpeechDependencyError(ApplicationServiceError):
    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(status_code=503, code="speech_ml_dependencies_missing", message=message, retryable=False, details=details)

def speech_ml_dependencies_available() -> tuple[bool, tuple[str, ...]]:
    required=("torch","transformers","peft","numpy","soundfile")
    missing=tuple(name for name in required if importlib.util.find_spec(name) is None)
    return (not missing,missing)

def _read_pcm16_mono(path: Path):
    import numpy as np
    with wave.open(str(path),"rb") as handle:
        frames=handle.readframes(handle.getnframes()); rate=handle.getframerate(); channels=handle.getnchannels(); width=handle.getsampwidth()
    if channels!=1 or width!=2: raise RuntimeError("Prepared audio must be mono PCM16 WAV.")
    return np.frombuffer(frames,dtype=np.int16).astype(np.float32)/32768.0, rate

def _normalized_optional(value: str | None)->str|None:
    value=(value or "").strip(); return value or None

def _hf_kwargs(*,revision:str|None,local_files_only:bool)->dict[str,object]:
    result={"local_files_only":local_files_only}
    if _normalized_optional(revision): result["revision"]=_normalized_optional(revision)
    return result



def _huggingface_load_kwargs(*, revision: str | None, local_files_only: bool) -> dict[str, object]:
    """Backward-compatible public helper used by contract tests."""
    return _hf_kwargs(revision=revision, local_files_only=local_files_only)


def _read_domain_prompt() -> str:
    """Read the optional prompt file for diagnostics; generation stays prompt-free."""
    if not settings.SPEECH_DOMAIN_PROMPT_ENABLED:
        return ""
    path = settings.speech_domain_prompt_path
    return " ".join(path.read_text(encoding="utf-8").split()) if path.is_file() else ""

def _resolve_device(torch, requested: str, *, fallback: str | None = None):
    requested=(requested or fallback or "auto").lower()
    if requested=="cuda" and not torch.cuda.is_available():
        raise SpeechDependencyError("CUDA was requested for speech inference, but CUDA is unavailable.")
    if requested=="auto": requested="cuda" if torch.cuda.is_available() else "cpu"
    return torch.device(requested)

class TransformersSpeechBackend:
    """General multilingual Whisper plus an optional small.en adapter stack.

    The general and adapter processors/models are deliberately separate. This
    prevents the Mission 2.6 small.en adapter contract from replacing Version
    2.9's multilingual ``openai/whisper-small`` production fallback.
    """
    def __init__(self)->None:
        self._bundle_status=validate_model_bundle(settings.speech_model_bundle_path)
        self._load_lock=threading.RLock(); self._inference_lock=threading.RLock()
        self._torch=None; self._asr_device=None; self._classifier_device=None; self._asr_dtype=None
        self._classifier_runtime=None
        self._general_processor=None; self._adapter_processor=None
        self._general_model=None; self._adapter_model=None; self._adapter_names_loaded:set[str]=set()

    @property
    def bundle_status(self)->BundleStatus: return self._bundle_status
    @property
    def available_adapters(self)->set[str]: return set(self._bundle_status.available_adapters)
    @property
    def general_model_loaded(self)->bool: return self._general_model is not None and self._general_processor is not None
    @property
    def classifier_loaded(self)->bool: return self._classifier_runtime is not None

    def _ensure_environment(self)->None:
        if self._torch is not None: return
        available,missing=speech_ml_dependencies_available()
        if not available: raise SpeechDependencyError("Install backend/requirements_ml.txt before enabling live speech.",{"missing":list(missing)})
        import torch
        self._torch=torch
        self._asr_device=_resolve_device(torch,settings.SPEECH_ASR_DEVICE,fallback=settings.SPEECH_INFERENCE_DEVICE)
        self._classifier_device=_resolve_device(torch,settings.SPEECH_CLASSIFIER_DEVICE,fallback="cpu")
        self._asr_dtype=torch.float16 if self._asr_device.type=="cuda" else torch.float32

    def _general_reference(self)->tuple[str,str|None,str,str|None]:
        manifest=self._bundle_status.manifest
        if settings.SPEECH_GENERAL_MODEL_SOURCE=="bundle" and manifest:
            asr=manifest.asr
            return (asr.general_model_id,asr.general_model_revision,asr.general_processor_id or asr.processor_id,asr.general_processor_revision or asr.processor_revision)
        return (settings.GENERAL_ASR_MODEL_ID,settings.GENERAL_ASR_MODEL_REVISION,settings.GENERAL_ASR_MODEL_ID,settings.GENERAL_ASR_MODEL_REVISION)

    def _adapter_reference(self)->tuple[str,str|None,str,str|None,bool]:
        manifest=self._bundle_status.manifest
        if not manifest: raise RuntimeError("A valid bundle manifest is required for adapters.")
        asr=manifest.asr
        return (asr.adapter_base_model_id,asr.adapter_base_model_revision,asr.adapter_processor_id or asr.processor_id,asr.adapter_processor_revision or asr.processor_revision,asr.adapter_english_only)

    def _load_processor(self,model_id:str,revision:str|None):
        from transformers import WhisperProcessor
        return WhisperProcessor.from_pretrained(model_id,**_hf_kwargs(revision=revision,local_files_only=settings.SPEECH_LOCAL_FILES_ONLY))

    def _load_whisper(self,model_id:str,revision:str|None):
        from transformers import WhisperForConditionalGeneration
        kwargs=_hf_kwargs(revision=revision,local_files_only=settings.SPEECH_LOCAL_FILES_ONLY)
        try: model=WhisperForConditionalGeneration.from_pretrained(model_id,dtype=self._asr_dtype,low_cpu_mem_usage=True,**kwargs)
        except TypeError: model=WhisperForConditionalGeneration.from_pretrained(model_id,torch_dtype=self._asr_dtype,low_cpu_mem_usage=True,**kwargs)
        return model.to(self._asr_device).eval()

    def _ensure_general_model(self)->None:
        if self._general_model is not None: return
        with self._load_lock:
            if self._general_model is not None: return
            self._ensure_environment(); model_id,revision,processor_id,processor_revision=self._general_reference()
            self._general_processor=self._load_processor(processor_id,processor_revision)
            self._general_model=self._load_whisper(model_id,revision)

    def _ensure_classifier(self)->None:
        if self._classifier_runtime is not None: return
        if not self._bundle_status.valid or not self._bundle_status.manifest or not self._bundle_status.classifier_available:
            raise RuntimeError("The accent classifier bundle is not valid.")
        with self._load_lock:
            if self._classifier_runtime is not None: return
            self._ensure_environment(); manifest=self._bundle_status.manifest; spec=manifest.accent_classifier
            runtime_dir=(settings.speech_model_bundle_path/(spec.runtime_dir or "accent_classifier/runtime")).resolve()
            if str(runtime_dir) not in sys.path: sys.path.insert(0,str(runtime_dir))
            module_name,class_name=(spec.runtime_class or "mission23.runtime.AccentClassifierRuntime").rsplit(".",1)
            runtime_cls=getattr(importlib.import_module(module_name),class_name)
            self._classifier_runtime=runtime_cls(settings.speech_model_bundle_path/'accent_classifier',device=str(self._classifier_device))

    def _ensure_adapter_model(self)->None:
        if self._adapter_model is not None: return
        if not self._bundle_status.valid or not self._bundle_status.manifest: raise RuntimeError("The adapter bundle is not valid.")
        with self._load_lock:
            if self._adapter_model is not None: return
            self._ensure_environment(); from peft import PeftModel
            base_id,base_revision,processor_id,processor_revision,_english_only=self._adapter_reference()
            self._adapter_processor=self._load_processor(processor_id,processor_revision)
            base=self._load_whisper(base_id,base_revision)
            enabled=[label for label,spec in self._bundle_status.manifest.routable_accents.items() if spec.enabled]
            if not enabled: raise RuntimeError("No enabled accent adapters are declared.")
            first=enabled[0]; root=settings.speech_model_bundle_path
            model=PeftModel.from_pretrained(base,root/self._bundle_status.manifest.routable_accents[first].adapter_dir,adapter_name=first,is_trainable=False)
            self._adapter_names_loaded.add(first)
            for label in enabled[1:]:
                model.load_adapter(root/self._bundle_status.manifest.routable_accents[label].adapter_dir,adapter_name=label,is_trainable=False); self._adapter_names_loaded.add(label)
            self._adapter_model=model.to(self._asr_device).eval()

    def _transcribe_with_model(self,audio:PreparedAudio,model,processor,model_used:str,*,english_only:bool)->ASRTranscript:
        waveform,rate=_read_pcm16_mono(audio.path)
        encoded=processor(waveform,sampling_rate=rate,return_tensors="pt",return_attention_mask=True)
        model_dtype=next(model.parameters()).dtype
        features=encoded.input_features.to(device=self._asr_device,dtype=model_dtype)
        kwargs:dict[str,object]={"input_features":features,"max_new_tokens":settings.SPEECH_MAX_NEW_TOKENS,"do_sample":False,"use_cache":True}
        mask=getattr(encoded,"attention_mask",None)
        if mask is not None: kwargs["attention_mask"]=mask.to(self._asr_device)
        if not english_only:
            kwargs["language"]=settings.SPEECH_LANGUAGE; kwargs["task"]=settings.SPEECH_TASK
        with self._torch.inference_mode(): generated=model.generate(**kwargs)
        transcript=processor.batch_decode(generated,skip_special_tokens=True)[0]
        return ASRTranscript(transcript=transcript,model_used=model_used)

    def classify(self,audio:PreparedAudio)->AccentPrediction:
        self._ensure_classifier(); waveform,rate=_read_pcm16_mono(audio.path)
        result=self._classifier_runtime.predict_audio(waveform,rate)
        manifest=self._bundle_status.manifest
        return AccentPrediction(label=str(result["accent"]),confidence=float(result["confidence"]),model_used=manifest.accent_classifier.model_name if manifest else "accent-classifier",available=True)

    def transcribe_general(self,audio:PreparedAudio)->ASRTranscript:
        self._ensure_general_model(); model_id,_,_,_=self._general_reference()
        with self._inference_lock: return self._transcribe_with_model(audio,self._general_model,self._general_processor,f"general · {model_id}",english_only=model_id.endswith(".en"))

    def transcribe_adapter(self,audio:PreparedAudio,accent_label:str)->ASRTranscript:
        self._ensure_adapter_model()
        if accent_label not in self._adapter_names_loaded: raise RuntimeError(f"Adapter not enabled: {accent_label}")
        spec=self._bundle_status.manifest.routable_accents[accent_label]
        english_only=self._adapter_reference()[4]
        with self._inference_lock:
            self._adapter_model.set_adapter(accent_label)
            return self._transcribe_with_model(audio,self._adapter_model,self._adapter_processor,spec.asr_config_name,english_only=english_only)

    def warm_up_general(self)->dict[str,object]:
        self._ensure_general_model(); import numpy as np
        waveform=np.zeros(settings.AUDIO_SAMPLE_RATE,dtype=np.float32)
        encoded=self._general_processor(waveform,sampling_rate=settings.AUDIO_SAMPLE_RATE,return_tensors="pt",return_attention_mask=True)
        dtype=next(self._general_model.parameters()).dtype
        kwargs={"input_features":encoded.input_features.to(self._asr_device,dtype=dtype),"max_new_tokens":1,"do_sample":False}
        if getattr(encoded,"attention_mask",None) is not None: kwargs["attention_mask"]=encoded.attention_mask.to(self._asr_device)
        model_id=self._general_reference()[0]
        if not model_id.endswith(".en"): kwargs.update(language=settings.SPEECH_LANGUAGE,task=settings.SPEECH_TASK)
        with self._inference_lock,self._torch.inference_mode(): self._general_model.generate(**kwargs)
        classifier_details: dict[str, object] = {
            "requested": bool(settings.ACCENT_CLASSIFICATION_ENABLED),
            "loaded": False,
            "device": str(self._classifier_device),
            "error": None,
        }
        if settings.ACCENT_CLASSIFICATION_ENABLED:
            try:
                self._ensure_classifier()
                classifier_details["loaded"] = True
            except Exception as exc:  # The safe general model must still start.
                classifier_details["error"] = type(exc).__name__
                logger.exception("Accent classifier warm-up failed; safe general ASR remains available.")
        return {
            "loaded": True,
            "device": str(self._asr_device),
            "model": model_id,
            "classifier": classifier_details,
        }
