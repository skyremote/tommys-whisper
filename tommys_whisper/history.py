"""Recording history so any past clip can be re-transcribed with a different
model or engine later.

Each entry is a pair of files in the history dir:
  <id>.wav   - the captured audio (16-bit PCM)
  <id>.json  - metadata + raw/formatted text
where <id> is a sortable timestamp like 20260624-130501-123.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional

import numpy as np

from . import audio
from .config import history_dir


@dataclass
class Entry:
    id: str
    created: float
    profile: str
    engine: str
    model: str
    duration: float
    raw_text: str
    formatted_text: str

    @property
    def wav_path(self) -> Path:
        return history_dir() / f"{self.id}.wav"

    @property
    def json_path(self) -> Path:
        return history_dir() / f"{self.id}.json"

    @property
    def preview(self) -> str:
        txt = (self.formatted_text or self.raw_text or "").replace("\n", " ").strip()
        return (txt[:80] + "…") if len(txt) > 80 else txt


def new_id() -> str:
    t = time.time()
    return time.strftime("%Y%m%d-%H%M%S-", time.localtime(t)) + f"{int((t % 1) * 1000):03d}"


def save(
    samples: np.ndarray,
    *,
    profile: str,
    engine: str,
    model: str,
    raw_text: str,
    formatted_text: str,
    limit: int = 50,
) -> Entry:
    entry = Entry(
        id=new_id(),
        created=time.time(),
        profile=profile,
        engine=engine,
        model=model,
        duration=audio.duration_seconds(samples),
        raw_text=raw_text,
        formatted_text=formatted_text,
    )
    audio.save_wav(entry.wav_path, samples)
    entry.json_path.write_text(json.dumps(asdict(entry), ensure_ascii=False, indent=2), encoding="utf-8")
    prune(limit)
    return entry


def _load_entry(json_path: Path) -> Optional[Entry]:
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        data.pop("wav_path", None)
        data.pop("json_path", None)
        data.pop("preview", None)
        return Entry(**data)
    except Exception:
        return None


def list_entries() -> List[Entry]:
    entries = []
    for jp in history_dir().glob("*.json"):
        e = _load_entry(jp)
        if e is not None:
            entries.append(e)
    entries.sort(key=lambda e: e.created, reverse=True)
    return entries


def get(entry_id: str) -> Optional[Entry]:
    return _load_entry(history_dir() / f"{entry_id}.json")


def load_samples(entry: Entry) -> np.ndarray:
    if entry.wav_path.exists():
        return audio.load_wav(entry.wav_path)
    return np.zeros(0, dtype="float32")


def update_text(entry: Entry, *, raw_text: str, formatted_text: str, model: str, engine: str) -> Entry:
    entry.raw_text = raw_text
    entry.formatted_text = formatted_text
    entry.model = model
    entry.engine = engine
    entry.json_path.write_text(json.dumps(asdict(entry), ensure_ascii=False, indent=2), encoding="utf-8")
    return entry


def delete(entry: Entry) -> None:
    for p in (entry.wav_path, entry.json_path):
        try:
            p.unlink(missing_ok=True)
        except Exception:
            pass


def prune(limit: int) -> None:
    entries = list_entries()
    for e in entries[max(0, limit):]:
        delete(e)
