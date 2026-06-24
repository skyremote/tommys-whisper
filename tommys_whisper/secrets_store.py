"""API-key storage.

Keys are optional — the app is fully offline by default. When the user does add
an OpenAI or Anthropic key (for cloud transcription or for the LLM that rewrites
a transcript), we keep it out of the plain JSON config.

Primary store: the OS keyring (Windows Credential Manager via `keyring`).
Fallback: a 0600-ish JSON file in the roaming AppData folder, used only if the
keyring backend is unavailable so the feature still works.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .config import APP_NAME, appdata_dir

_SERVICE = f"{APP_NAME}.apikeys"
_VALID = {"openai", "anthropic"}


def _fallback_path() -> Path:
    return appdata_dir() / "keys.json"


def _read_fallback() -> dict:
    p = _fallback_path()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _write_fallback(data: dict) -> None:
    p = _fallback_path()
    p.write_text(json.dumps(data), encoding="utf-8")
    try:
        p.chmod(0o600)
    except Exception:
        pass


def get_key(name: str) -> Optional[str]:
    if name not in _VALID:
        return None
    try:
        import keyring

        val = keyring.get_password(_SERVICE, name)
        if val:
            return val
    except Exception:
        pass
    return _read_fallback().get(name) or None


def set_key(name: str, value: str) -> None:
    if name not in _VALID:
        raise ValueError(f"unknown key name: {name}")
    value = (value or "").strip()
    try:
        import keyring

        if value:
            keyring.set_password(_SERVICE, name, value)
        else:
            try:
                keyring.delete_password(_SERVICE, name)
            except Exception:
                pass
        return
    except Exception:
        # keyring unavailable — use the encrypted-at-rest-ish fallback file.
        data = _read_fallback()
        if value:
            data[name] = value
        else:
            data.pop(name, None)
        _write_fallback(data)


def has_key(name: str) -> bool:
    return bool(get_key(name))
