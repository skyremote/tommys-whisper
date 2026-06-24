"""Configuration, profiles and on-disk paths for Tommy's Whisper.

All user state lives under the per-user AppData folders on Windows (and falls
back to ~/.config style paths elsewhere so the code still imports on macOS/Linux
for development). Nothing here touches the network.
"""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict

APP_NAME = "TommysWhisper"
DISPLAY_NAME = "Tommy's Whisper"
AUTOSTART_KEY = "TommysWhisper"


def _base_dir(env_var: str, posix_subpath: str) -> Path:
    """Resolve a per-user base directory, creating it if needed."""
    root = os.environ.get(env_var)
    base = Path(root) if root else (Path.home() / posix_subpath)
    target = base / APP_NAME
    target.mkdir(parents=True, exist_ok=True)
    return target


def appdata_dir() -> Path:
    """Roaming config (settings, profiles)."""
    return _base_dir("APPDATA", ".config")


def localdata_dir() -> Path:
    """Local data (models, recording history) — large, machine-specific."""
    return _base_dir("LOCALAPPDATA", ".local/share")


def config_path() -> Path:
    return appdata_dir() / "config.json"


def history_dir() -> Path:
    d = localdata_dir() / "history"
    d.mkdir(parents=True, exist_ok=True)
    return d


def models_dir() -> Path:
    d = localdata_dir() / "models"
    d.mkdir(parents=True, exist_ok=True)
    return d


# --- Default configuration ---------------------------------------------------

DEFAULT_PROFILES: Dict[str, Dict[str, Any]] = {
    "Raw": {
        "stt_engine": "local",          # local | openai
        "stt_model": "large-v3-turbo",
        "formatter": "none",            # none | openai | anthropic
        "instructions": "",
        "paste": True,
    },
    "Tidy": {
        "stt_engine": "local",
        "stt_model": "large-v3-turbo",
        "formatter": "none",
        "instructions": "",
        "paste": True,
        # 'Tidy' relies on the local light cleaner (capitalisation, spacing,
        # spoken-punctuation) which always runs before any LLM formatter.
        "local_clean": True,
    },
    "Email": {
        "stt_engine": "local",
        "stt_model": "large-v3-turbo",
        "formatter": "anthropic",
        "instructions": (
            "Rewrite the transcript as a clear, well-punctuated email body. "
            "Keep my meaning and tone, fix grammar and filler, use short "
            "paragraphs. Output only the email body, no preamble."
        ),
        "paste": True,
    },
    "Prompt for AI": {
        "stt_engine": "local",
        "stt_model": "large-v3-turbo",
        "formatter": "openai",
        "instructions": (
            "Turn this spoken thought into a clean, specific prompt for an AI "
            "assistant. Keep all detail, remove filler, structure it logically. "
            "Output only the prompt."
        ),
        "paste": True,
    },
}

DEFAULT_CONFIG: Dict[str, Any] = {
    "active_profile": "Raw",
    "theme": "light",          # light | dark — surfaced as a dashboard toggle
    "hotkey": {
        "key": "f9",          # see hotkeys.KEYMAP for valid values
        "mode": "toggle",     # toggle | push
    },
    "device": "auto",          # auto | cuda | cpu
    "compute_type": "float16", # float16 (GPU) | int8 (CPU) — auto-downgraded on fallback
    "language": "auto",        # auto | en | de | ...
    "beam_size": 1,             # 1 = snappiest
    "vad_filter": True,
    "autostart": True,
    "play_sounds": True,
    "history_limit": 50,
    "typing_wpm": 40,           # baseline used for the "time saved" stat
    "openai_model_format": "gpt-4o-mini",
    "openai_model_stt": "gpt-4o-transcribe",
    "anthropic_model": "claude-3-5-haiku-latest",
    # Customisation surfaced in the dashboard:
    "dictionary": [             # spoken -> written corrections (names, jargon)
        # {"from": "navaigate", "to": "NavAIgate"}
    ],
    "snippets": [               # trigger phrase -> expansion
        # {"trigger": "my email", "expand": "tommy@example.com"}
    ],
    "profiles": DEFAULT_PROFILES,
}


def _merge_defaults(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Fill any missing top-level keys (forward-compatible upgrades)."""
    merged = deepcopy(DEFAULT_CONFIG)
    for k, v in (cfg or {}).items():
        if k == "profiles" and isinstance(v, dict):
            # keep user's profiles but ensure each has all fields
            profiles = {}
            for name, prof in v.items():
                base = deepcopy(DEFAULT_PROFILES["Raw"])
                base.update(prof or {})
                profiles[name] = base
            merged["profiles"] = profiles or merged["profiles"]
        elif k == "hotkey" and isinstance(v, dict):
            merged["hotkey"].update(v)
        else:
            merged[k] = v
    return merged


def load_config() -> Dict[str, Any]:
    path = config_path()
    if path.exists():
        try:
            return _merge_defaults(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            # Corrupt config — keep a backup, start fresh.
            try:
                path.replace(path.with_suffix(".json.bak"))
            except Exception:
                pass
    cfg = deepcopy(DEFAULT_CONFIG)
    save_config(cfg)
    return cfg


def save_config(cfg: Dict[str, Any]) -> None:
    path = config_path()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def active_profile(cfg: Dict[str, Any]) -> Dict[str, Any]:
    name = cfg.get("active_profile", "Raw")
    profiles = cfg.get("profiles", DEFAULT_PROFILES)
    return profiles.get(name) or next(iter(profiles.values()))
