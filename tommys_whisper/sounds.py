"""Tiny audible cues for start/stop/done. Windows-only; silent elsewhere."""

from __future__ import annotations

import os
import threading


def _beep(freq: int, ms: int) -> None:
    if os.name != "nt":
        return
    try:
        import winsound

        winsound.Beep(freq, ms)
    except Exception:
        pass


def _async(freq: int, ms: int) -> None:
    threading.Thread(target=_beep, args=(freq, ms), daemon=True).start()


def start_cue() -> None:
    _async(880, 90)


def stop_cue() -> None:
    _async(620, 90)


def done_cue() -> None:
    _async(1040, 70)


def error_cue() -> None:
    _async(300, 200)
