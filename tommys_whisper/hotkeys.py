"""Global hotkey manager supporting both push-to-talk and toggle modes.

The user binds a single key (default F9). Behaviour depends on the active mode,
which can be flipped live from the tray menu:

  * toggle  - tap once to start recording, tap again to stop.
  * push    - hold to record, release to stop (push-to-talk).

We listen to a single key so the same binding can serve either mode. Auto-repeat
key-down events while a key is held are de-bounced via an internal `_down` flag.
"""

from __future__ import annotations

from typing import Callable, Dict, Optional


def _keymap() -> Dict[str, object]:
    """Map config key names to pynput keys (built lazily; pynput is Windows/X11)."""
    from pynput import keyboard

    k = keyboard.Key
    return {
        "f1": k.f1, "f2": k.f2, "f3": k.f3, "f4": k.f4, "f5": k.f5, "f6": k.f6,
        "f7": k.f7, "f8": k.f8, "f9": k.f9, "f10": k.f10, "f11": k.f11, "f12": k.f12,
        "ctrl_r": k.ctrl_r, "ctrl_l": k.ctrl_l,
        "alt_r": k.alt_r, "alt_l": k.alt_l,
        "cmd": k.cmd, "cmd_r": k.cmd_r,
        "scroll_lock": k.scroll_lock, "pause": k.pause,
        "insert": k.insert, "home": k.home, "end": k.end,
        "caps_lock": k.caps_lock,
    }


# Human-friendly labels for the settings dropdown.
KEY_CHOICES = [
    "f9", "f8", "f10", "f7", "f6", "f12",
    "ctrl_r", "alt_r", "scroll_lock", "pause", "insert", "caps_lock",
]


class HotkeyManager:
    """Runs a pynput listener on its own thread and fires recorder callbacks."""

    def __init__(
        self,
        get_hotkey: Callable[[], Dict[str, str]],
        on_start: Callable[[], None],
        on_stop: Callable[[], None],
        on_toggle: Callable[[], None],
    ) -> None:
        self._get_hotkey = get_hotkey
        self._on_start = on_start
        self._on_stop = on_stop
        self._on_toggle = on_toggle
        self._listener = None
        self._down = False

    def _target(self):
        cfg = self._get_hotkey() or {}
        return _keymap().get(cfg.get("key", "f9"))

    def _mode(self) -> str:
        cfg = self._get_hotkey() or {}
        return cfg.get("mode", "toggle")

    def _matches(self, key) -> bool:
        target = self._target()
        if target is None:
            return False
        return key == target

    def _press(self, key) -> None:
        if not self._matches(key) or self._down:
            return
        self._down = True
        if self._mode() == "push":
            self._on_start()
        else:
            self._on_toggle()

    def _release(self, key) -> None:
        if not self._matches(key):
            return
        self._down = False
        if self._mode() == "push":
            self._on_stop()

    def start(self) -> None:
        from pynput import keyboard

        self._listener = keyboard.Listener(on_press=self._press, on_release=self._release)
        self._listener.daemon = True
        self._listener.start()

    def stop(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None
