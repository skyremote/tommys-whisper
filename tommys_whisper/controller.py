"""The dictation controller — the brain that the tray, hotkeys and dashboard all
drive. Owns config, the recorder, and the capture -> transcribe -> format ->
post-process -> paste -> history pipeline.
"""

from __future__ import annotations

import threading
from typing import Callable, Dict, List, Optional

from . import (
    autostart,
    config as cfgmod,
    format_text,
    history,
    output,
    post_process,
    sounds,
    transcribe,
)
from .audio import Recorder

# Statuses surfaced to the UI.
IDLE = "idle"
RECORDING = "recording"
WORKING = "working"

_MIN_SAMPLES = 1600  # ~0.1s — ignore accidental taps


class Controller:
    def __init__(self) -> None:
        self.cfg: Dict = cfgmod.load_config()
        self.recorder = Recorder()
        self.status: str = IDLE
        self._lock = threading.Lock()
        # UI listeners: called (no args) whenever state/history/config changes.
        self._listeners: List[Callable[[], None]] = []
        # Optional toast callback set by the tray: notify(title, message).
        self.notify: Callable[[str, str], None] = lambda *_: None

    # --- config ----------------------------------------------------------
    def get_config(self) -> Dict:
        return self.cfg

    def save_config(self, new_cfg: Optional[Dict] = None) -> Dict:
        if new_cfg is not None:
            self.cfg = new_cfg
        cfgmod.save_config(self.cfg)
        self._emit()
        return self.cfg

    def update(self, **changes) -> Dict:
        self.cfg.update(changes)
        return self.save_config()

    def set_active_profile(self, name: str) -> Dict:
        if name in self.cfg.get("profiles", {}):
            self.cfg["active_profile"] = name
            return self.save_config()
        return self.cfg

    def set_mode(self, mode: str) -> Dict:
        if mode in ("toggle", "push"):
            self.cfg.setdefault("hotkey", {})["mode"] = mode
            return self.save_config()
        return self.cfg

    def set_theme(self, theme: str) -> Dict:
        if theme in ("light", "dark"):
            self.cfg["theme"] = theme
            return self.save_config()
        return self.cfg

    def apply_autostart(self) -> None:
        autostart.set_autostart(bool(self.cfg.get("autostart", True)))

    # --- UI listeners ----------------------------------------------------
    def add_listener(self, fn: Callable[[], None]) -> None:
        self._listeners.append(fn)

    def _emit(self) -> None:
        for fn in list(self._listeners):
            try:
                fn()
            except Exception:
                pass

    def _set_status(self, status: str) -> None:
        self.status = status
        self._emit()

    # --- recording control (called by hotkeys / tray / dashboard) --------
    def toggle(self) -> None:
        if self.recorder.is_recording:
            self.stop()
        else:
            self.start()

    def start(self) -> None:
        if self.recorder.is_recording:
            return
        if self.recorder.start():
            if self.cfg.get("play_sounds", True):
                sounds.start_cue()
            self._set_status(RECORDING)

    def stop(self) -> None:
        if not self.recorder.is_recording:
            return
        samples = self.recorder.stop()
        if self.cfg.get("play_sounds", True):
            sounds.stop_cue()
        self._set_status(WORKING)
        # Heavy work off the hotkey thread.
        threading.Thread(target=self._process, args=(samples,), daemon=True).start()

    # --- pipeline --------------------------------------------------------
    def _process(self, samples) -> None:
        with self._lock:
            try:
                if samples is None or len(samples) < _MIN_SAMPLES:
                    self._set_status(IDLE)
                    return
                profile = cfgmod.active_profile(self.cfg)
                engine = transcribe.get_engine(profile, self.cfg)
                engine_label = "openai" if profile.get("stt_engine") == "openai" else "local"
                model = (
                    self.cfg.get("openai_model_stt", "gpt-4o-transcribe")
                    if engine_label == "openai"
                    else profile.get("stt_model", "large-v3-turbo")
                )
                raw = engine.transcribe(
                    samples,
                    model_name=profile.get("stt_model", "large-v3-turbo"),
                    language=self.cfg.get("language", "auto"),
                    beam_size=self.cfg.get("beam_size", 1),
                    vad_filter=self.cfg.get("vad_filter", True),
                )
                formatted = format_text.format_text(raw, profile, self.cfg)
                final = post_process.apply(formatted, self.cfg)
                output.deliver(final, paste=bool(profile.get("paste", True)))
                history.save(
                    samples,
                    profile=self.cfg.get("active_profile", "Raw"),
                    engine=engine_label,
                    model=model,
                    raw_text=raw,
                    formatted_text=final,
                    limit=int(self.cfg.get("history_limit", 50)),
                )
                if self.cfg.get("play_sounds", True):
                    sounds.done_cue()
                if final:
                    self.notify("Pasted", final[:120])
            except Exception as exc:  # never crash the resident app
                if self.cfg.get("play_sounds", True):
                    sounds.error_cue()
                self.notify("Transcription failed", str(exc)[:160])
            finally:
                self._set_status(IDLE)

    # --- re-transcribe a past clip with a different model/engine ---------
    def retranscribe(self, entry_id: str, model: str, engine: str = "local") -> Optional[Dict]:
        entry = history.get(entry_id)
        if entry is None:
            return None
        samples = history.load_samples(entry)
        if len(samples) == 0:
            return None
        profile = dict(cfgmod.active_profile(self.cfg))
        profile["stt_engine"] = engine
        profile["stt_model"] = model
        eng = transcribe.get_engine(profile, self.cfg)
        raw = eng.transcribe(
            samples,
            model_name=model,
            language=self.cfg.get("language", "auto"),
            beam_size=self.cfg.get("beam_size", 1),
            vad_filter=self.cfg.get("vad_filter", True),
        )
        formatted = format_text.format_text(raw, profile, self.cfg)
        final = post_process.apply(formatted, self.cfg)
        history.update_text(entry, raw_text=raw, formatted_text=final, model=model, engine=engine)
        output.deliver(final, paste=False)  # re-runs copy only, don't surprise-paste
        self._emit()
        return {"id": entry.id, "text": final, "model": model, "engine": engine}
