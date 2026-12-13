from __future__ import annotations

from pathlib import Path

import pytest

from config import settings
from services.speech.provider import (
    TransformersSpeechBackend,
    _huggingface_load_kwargs,
    _read_domain_prompt,
)


def test_empty_huggingface_revision_is_not_sent():
    assert _huggingface_load_kwargs(
        revision="",
        local_files_only=False,
    ) == {"local_files_only": False}


def test_named_huggingface_revision_is_preserved():
    assert _huggingface_load_kwargs(
        revision="main",
        local_files_only=True,
    ) == {"local_files_only": True, "revision": "main"}


def test_museum_vocabulary_contains_high_risk_names(monkeypatch, tmp_path: Path):
    vocabulary = tmp_path / "museum_vocabulary.txt"
    vocabulary.write_text(
        "Tutankhamun. Tut's Golden Burial Mask. Alexander the Great.",
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "SPEECH_DOMAIN_PROMPT_ENABLED", True)
    monkeypatch.setattr(settings, "SPEECH_DOMAIN_PROMPT_FILE", str(vocabulary))

    prompt = _read_domain_prompt()

    assert "Tut's Golden Burial Mask" in prompt
    assert "Alexander the Great" in prompt


def test_domain_prompt_is_diagnostic_only_when_disabled(monkeypatch, tmp_path: Path):
    vocabulary = tmp_path / "museum_vocabulary.txt"
    vocabulary.write_text("Tutankhamun", encoding="utf-8")
    monkeypatch.setattr(settings, "SPEECH_DOMAIN_PROMPT_ENABLED", False)
    monkeypatch.setattr(settings, "SPEECH_DOMAIN_PROMPT_FILE", str(vocabulary))
    assert _read_domain_prompt() == ""


def test_generation_casts_features_and_passes_attention_mask(monkeypatch, tmp_path: Path):
    torch = pytest.importorskip("torch")
    import numpy as np

    from services.speech import provider as provider_module
    from services.speech.contracts import PreparedAudio

    class FakeInputs:
        input_features = torch.zeros((1, 80, 10), dtype=torch.float32)
        attention_mask = torch.ones((1, 10), dtype=torch.long)

    class FakeProcessor:
        def __call__(self, *_args, **kwargs):
            assert kwargs["return_attention_mask"] is True
            return FakeInputs()

        def batch_decode(self, *_args, **_kwargs):
            return ["Tell me about the Golden Throne."]

    class FakeModel:
        def __init__(self):
            self.weight = torch.nn.Parameter(torch.zeros(1, dtype=torch.float16))
            self.kwargs = None

        def parameters(self):
            return iter([self.weight])

        def generate(self, **kwargs):
            self.kwargs = kwargs
            return torch.tensor([[1, 2, 3]])

    monkeypatch.setattr(
        provider_module,
        "_read_pcm16_mono",
        lambda _path: (np.zeros(1600, dtype=np.float32), 16000),
    )

    backend = TransformersSpeechBackend()
    backend._torch = torch
    backend._asr_device = torch.device("cpu")
    model = FakeModel()
    processor = FakeProcessor()
    audio = PreparedAudio(
        path=tmp_path / "query.wav",
        duration_seconds=0.1,
        sample_rate=16000,
        channels=1,
        source_suffix=".wav",
        source_content_type="audio/wav",
    )

    result = backend._transcribe_with_model(
        audio,
        model,
        processor,
        "test-model",
        english_only=False,
    )

    assert result.transcript == "Tell me about the Golden Throne."
    assert model.kwargs["input_features"].dtype == torch.float16
    assert "attention_mask" in model.kwargs
    assert model.kwargs["language"] == settings.SPEECH_LANGUAGE
    assert model.kwargs["task"] == settings.SPEECH_TASK
    assert "prompt_ids" not in model.kwargs


def test_english_only_adapter_generation_omits_language_and_task(monkeypatch, tmp_path: Path):
    torch = pytest.importorskip("torch")
    import numpy as np

    from services.speech import provider as provider_module
    from services.speech.contracts import PreparedAudio

    class FakeInputs:
        input_features = torch.zeros((1, 80, 10), dtype=torch.float32)
        attention_mask = torch.ones((1, 10), dtype=torch.long)

    class FakeProcessor:
        def __call__(self, *_args, **_kwargs):
            return FakeInputs()
        def batch_decode(self, *_args, **_kwargs):
            return ["Where is the gift shop?"]

    class FakeModel:
        def __init__(self):
            self.weight = torch.nn.Parameter(torch.zeros(1, dtype=torch.float32))
            self.kwargs = None
        def parameters(self):
            return iter([self.weight])
        def generate(self, **kwargs):
            self.kwargs = kwargs
            return torch.tensor([[1]])

    monkeypatch.setattr(provider_module, "_read_pcm16_mono", lambda _path: (np.zeros(1600, dtype=np.float32), 16000))
    backend = TransformersSpeechBackend()
    backend._torch = torch
    backend._asr_device = torch.device("cpu")
    model = FakeModel()
    result = backend._transcribe_with_model(
        PreparedAudio(tmp_path / "q.wav", 0.1, 16000, 1, ".wav", "audio/wav"),
        model,
        FakeProcessor(),
        "adapter",
        english_only=True,
    )
    assert result.transcript == "Where is the gift shop?"
    assert "language" not in model.kwargs
    assert "task" not in model.kwargs
