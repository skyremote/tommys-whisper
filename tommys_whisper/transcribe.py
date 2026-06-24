"""Transcription engines: local faster-whisper (GPU) and optional OpenAI cloud.

Anthropic is intentionally absent here — Claude has no speech-to-text API. It is
used only for *formatting* the transcript (see format_text.py).
"""

from __future__ import annotations

import io
import wave
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np

from . import audio, cuda_setup
from .config import models_dir

# Friendly model name -> faster-whisper size / HF CT2 repo id.
MODELS: Dict[str, str] = {
    "large-v3-turbo": "deepdml/faster-whisper-large-v3-turbo-ct2",
    "distil-large-v3": "Systran/faster-distil-whisper-large-v3",
    "large-v3": "large-v3",
    "medium": "medium",
    "small": "small",
    "small.en": "small.en",
    "base": "base",
    "tiny": "tiny",
    "tiny.en": "tiny.en",
}

# Order shown in the settings dropdown (fastest-feeling first for this app).
MODEL_CHOICES = [
    "large-v3-turbo",
    "distil-large-v3",
    "small.en",
    "medium",
    "large-v3",
    "base",
    "tiny",
]


class LocalEngine:
    """Caches loaded WhisperModel instances across recordings."""

    _cache: Dict[Tuple[str, str, str], object] = {}

    def __init__(self, device: str = "auto", compute_type: str = "float16") -> None:
        self.device = device
        self.compute_type = compute_type
        cuda_setup.prepare_cuda()

    def _resolve_device(self) -> Tuple[str, str]:
        if self.device == "auto":
            if cuda_setup.cuda_available():
                return "cuda", self.compute_type or "float16"
            return "cpu", "int8"
        if self.device == "cuda":
            return "cuda", self.compute_type or "float16"
        return "cpu", "int8"

    def load(self, model_name: str):
        from faster_whisper import WhisperModel

        repo = MODELS.get(model_name, model_name)
        device, compute = self._resolve_device()
        key = (repo, device, compute)
        if key in self._cache:
            return self._cache[key]
        try:
            model = WhisperModel(
                repo,
                device=device,
                compute_type=compute,
                download_root=str(models_dir()),
            )
        except Exception:
            # Hard fallback: CPU int8 always works, never crash the app.
            model = WhisperModel(
                repo,
                device="cpu",
                compute_type="int8",
                download_root=str(models_dir()),
            )
        self._cache[key] = model
        return model

    def transcribe(
        self,
        samples: np.ndarray,
        model_name: str = "large-v3-turbo",
        language: str = "auto",
        beam_size: int = 1,
        vad_filter: bool = True,
    ) -> str:
        if samples is None or len(samples) == 0:
            return ""
        model = self.load(model_name)
        lang = None if language in ("auto", "", None) else language
        kwargs = dict(language=lang, beam_size=max(1, beam_size))
        try:
            segments, _info = model.transcribe(samples, vad_filter=vad_filter, **kwargs)
            text = "".join(seg.text for seg in segments)
        except Exception:
            # VAD/onnx can be the culprit in a frozen build — retry without it.
            segments, _info = model.transcribe(samples, vad_filter=False, **kwargs)
            text = "".join(seg.text for seg in segments)
        return text.strip()


def _samples_to_wav_bytes(samples: np.ndarray) -> bytes:
    buf = io.BytesIO()
    pcm = (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(audio.CHANNELS)
        wav.setsampwidth(2)
        wav.setframerate(audio.SAMPLE_RATE)
        wav.writeframes(pcm.tobytes())
    return buf.getvalue()


class OpenAIEngine:
    """Cloud transcription via OpenAI's audio endpoint (opt-in, needs a key)."""

    def __init__(self, api_key: str, model: str = "gpt-4o-transcribe") -> None:
        self.api_key = api_key
        self.model = model

    def transcribe(self, samples: np.ndarray, language: str = "auto", **_) -> str:
        if samples is None or len(samples) == 0:
            return ""
        import requests

        files = {"file": ("audio.wav", _samples_to_wav_bytes(samples), "audio/wav")}
        data = {"model": self.model}
        if language not in ("auto", "", None):
            data["language"] = language
        resp = requests.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            files=files,
            data=data,
            timeout=120,
        )
        resp.raise_for_status()
        return (resp.json().get("text") or "").strip()


def get_engine(profile: Dict, cfg: Dict):
    """Pick the transcription engine for a profile. Falls back to local."""
    from . import secrets_store

    if profile.get("stt_engine") == "openai":
        key = secrets_store.get_key("openai")
        if key:
            return OpenAIEngine(key, cfg.get("openai_model_stt", "gpt-4o-transcribe"))
    return LocalEngine(cfg.get("device", "auto"), cfg.get("compute_type", "float16"))
