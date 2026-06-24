"""Microphone capture.

Records mono 16 kHz float32 audio from the default input device into memory.
faster-whisper accepts the float32 numpy array directly (no temp file needed for
transcription), and we additionally write a 16-bit WAV for the re-transcribe
history.
"""

from __future__ import annotations

import threading
import wave
from pathlib import Path
from typing import Optional

import numpy as np

SAMPLE_RATE = 16000
CHANNELS = 1


class Recorder:
    """Thread-safe push/toggle recorder around a sounddevice InputStream."""

    def __init__(self) -> None:
        self._frames: list = []
        self._stream = None
        self._recording = False
        self._lock = threading.Lock()

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start(self) -> bool:
        import sounddevice as sd  # imported lazily so the module loads on CI

        with self._lock:
            if self._recording:
                return False
            self._frames = []
            self._recording = True
            self._stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype="float32",
                callback=self._callback,
            )
            self._stream.start()
            return True

    def _callback(self, indata, frames, time_info, status) -> None:  # noqa: ANN001
        if self._recording:
            self._frames.append(indata.copy())

    def stop(self) -> np.ndarray:
        """Stop and return the captured mono float32 samples (possibly empty)."""
        with self._lock:
            if not self._recording:
                return np.zeros(0, dtype="float32")
            self._recording = False
            stream = self._stream
            self._stream = None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass
        if not self._frames:
            return np.zeros(0, dtype="float32")
        return np.concatenate(self._frames, axis=0).reshape(-1).astype("float32")


def save_wav(path: Path, samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> Path:
    """Persist float32 samples as 16-bit PCM WAV for the history store."""
    path = Path(path)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(CHANNELS)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(pcm.tobytes())
    return path


def load_wav(path: Path) -> np.ndarray:
    """Read a 16-bit PCM WAV back into float32 samples for re-transcription."""
    with wave.open(str(path), "rb") as wav:
        frames = wav.readframes(wav.getnframes())
    pcm = np.frombuffer(frames, dtype="<i2").astype("float32") / 32767.0
    return pcm


def duration_seconds(samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> float:
    return round(len(samples) / float(sample_rate), 2) if len(samples) else 0.0
