"""The dashboard window: a native WebView2 (Edge) window rendering the web UI,
with a Python API bridged in via pywebview's js_api.

The window is created hidden and shown on demand (from the tray). Closing it
hides it rather than quitting, so the app keeps living in the tray.
"""

from __future__ import annotations

import time
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

from . import history, secrets_store, stats
from .config import DISPLAY_NAME
from .controller import Controller
from .hotkeys import KEY_CHOICES
from .transcribe import MODEL_CHOICES

try:
    from ._version import __version__
except Exception:  # pragma: no cover
    __version__ = "v0.1.0"

WEBUI_DIR = Path(__file__).resolve().parent / "webui"


def _day_label(ts: float) -> str:
    d = date.fromtimestamp(ts)
    today = date.today()
    delta = (today - d).days
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Yesterday"
    return d.strftime("%a")


def _history_payload() -> List[Dict]:
    out = []
    for e in history.list_entries():
        out.append(
            {
                "id": e.id,
                "preview": e.preview,
                "profile": e.profile,
                "engine": e.engine,
                "model": e.model,
                "time": datetime.fromtimestamp(e.created).strftime("%H:%M"),
                "day": _day_label(e.created),
                "date": datetime.fromtimestamp(e.created).strftime("%b %d, %Y"),
                "duration": e.duration,
            }
        )
    return out


class Api:
    """Methods here are callable from JS as window.pywebview.api.<name>(...)."""

    def __init__(self, controller: Controller) -> None:
        self.c = controller

    # --- read -----------------------------------------------------------
    def get_state(self) -> Dict:
        cfg = self.c.get_config()
        return {
            "version": __version__,
            "status": self.c.status,
            "config": cfg,
            "stats": stats.compute(int(cfg.get("typing_wpm", 40))),
            "history": _history_payload(),
            "model_choices": MODEL_CHOICES,
            "hotkey_keys": KEY_CHOICES,
            "keys": {
                "openai": secrets_store.has_key("openai"),
                "anthropic": secrets_store.has_key("anthropic"),
            },
        }

    def get_status(self) -> Dict:
        return {"status": self.c.status}

    # --- recording ------------------------------------------------------
    def toggle_recording(self) -> Dict:
        self.c.toggle()
        return {"status": self.c.status}

    # --- mutate ---------------------------------------------------------
    def set_theme(self, theme: str) -> Dict:
        return self.c.set_theme(theme)

    def set_active_profile(self, name: str) -> Dict:
        return self.c.set_active_profile(name)

    def set_mode(self, mode: str) -> Dict:
        return self.c.set_mode(mode)

    def save_profile(self, name: str, profile: Dict) -> Dict:
        cfg = self.c.get_config()
        profiles = cfg.setdefault("profiles", {})
        base = {
            "stt_engine": "local",
            "stt_model": "large-v3-turbo",
            "formatter": "none",
            "instructions": "",
            "paste": True,
        }
        base.update(profile or {})
        profiles[name] = base
        return self.c.save_config()

    def delete_profile(self, name: str) -> Dict:
        cfg = self.c.get_config()
        profiles = cfg.get("profiles", {})
        if name in profiles and len(profiles) > 1:
            profiles.pop(name, None)
            if cfg.get("active_profile") == name:
                cfg["active_profile"] = next(iter(profiles))
        return self.c.save_config()

    def save_dictionary(self, items: List[Dict]) -> Dict:
        return self.c.update(dictionary=items or [])

    def save_snippets(self, items: List[Dict]) -> Dict:
        return self.c.update(snippets=items or [])

    def save_settings(self, patch: Dict) -> Dict:
        patch = patch or {}
        cfg = self.c.get_config()
        default_model = patch.pop("default_model", None)
        if "hotkey" in patch and isinstance(patch["hotkey"], dict):
            cfg.setdefault("hotkey", {}).update(patch.pop("hotkey"))
        cfg.update(patch)
        # Apply the chosen default model to every profile's local model so the
        # Settings "default model" acts as a global default.
        if default_model:
            cfg["default_model"] = default_model
            for prof in cfg.get("profiles", {}).values():
                prof["stt_model"] = default_model
        self.c.save_config()
        self.c.apply_autostart()
        return cfg

    def set_api_key(self, name: str, value: str) -> Dict:
        secrets_store.set_key(name, value)
        return {"saved": secrets_store.has_key(name)}

    def retranscribe(self, entry_id: str, model: str, engine: str = "local") -> Optional[Dict]:
        return self.c.retranscribe(entry_id, model, engine)

    def delete_history(self, entry_id: str) -> Dict:
        e = history.get(entry_id)
        if e:
            history.delete(e)
        return {"ok": True}

    def copy_history(self, entry_id: str) -> Dict:
        from . import output

        e = history.get(entry_id)
        if e:
            output.copy_to_clipboard(e.formatted_text or e.raw_text)
        return {"ok": True}


class Dashboard:
    def __init__(self, controller: Controller) -> None:
        self.controller = controller
        self.api = Api(controller)
        self.window = None
        self._quitting = False

    def build(self):
        import webview

        index = str(WEBUI_DIR / "index.html")
        self.window = webview.create_window(
            DISPLAY_NAME,
            url=index,
            js_api=self.api,
            width=1040,
            height=720,
            min_size=(880, 600),
            hidden=True,
            background_color="#f4f5f7",
        )
        self.window.events.closing += self._on_closing
        return self.window

    def _on_closing(self):
        if self._quitting:
            return True  # allow the real shutdown
        # Otherwise hide instead of destroy so the app keeps living in the tray.
        try:
            self.window.hide()
        except Exception:
            pass
        return False  # cancel the close

    def quit(self) -> None:
        self._quitting = True
        try:
            if self.window is not None:
                self.window.destroy()
        except Exception:
            pass

    def show(self) -> None:
        if self.window is not None:
            try:
                self.window.show()
                self.window.restore()
            except Exception:
                pass

    def start(self, on_loaded=None) -> None:
        """Blocking — runs the GUI loop on the calling (main) thread."""
        import webview

        webview.start(func=on_loaded, gui="edgechromium", private_mode=False)
