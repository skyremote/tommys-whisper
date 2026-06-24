"""Turn a raw transcript into the final text a profile wants.

Two layers:
  1. A fast, offline local cleaner (spoken punctuation, spacing, capitalisation).
  2. An optional LLM rewrite (OpenAI or Anthropic/Claude) driven by the profile's
     custom instruction. This is where an API key earns its keep — and the ONLY
     place Anthropic is used, because Claude cannot transcribe audio.
"""

from __future__ import annotations

import re
from typing import Dict

from . import secrets_store

# Spoken-punctuation map for the local cleaner (opt-in per profile via local_clean).
_SPOKEN = [
    (r"\bnew paragraph\b", "\n\n"),
    (r"\bnew line\b", "\n"),
    (r"\bfull stop\b", "."),
    (r"\bperiod\b", "."),
    (r"\bcomma\b", ","),
    (r"\bquestion mark\b", "?"),
    (r"\bexclamation mark\b", "!"),
    (r"\bopen quote\b", '"'),
    (r"\bclose quote\b", '"'),
]


def local_clean(text: str) -> str:
    """Lightweight, deterministic tidy-up. No network."""
    if not text:
        return text
    out = text.strip()
    for pat, rep in _SPOKEN:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    # Collapse spaces, fix spacing around punctuation.
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r"\s+([,.!?;:])", r"\1", out)
    out = re.sub(r"\n[ \t]+", "\n", out)
    # Capitalise the first letter of each sentence.
    def _cap(m: re.Match) -> str:
        return m.group(1) + m.group(2).upper()

    out = re.sub(r"(^|[.!?]\s+)([a-z])", _cap, out)
    return out.strip()


def _openai_rewrite(text: str, instruction: str, model: str, api_key: str) -> str:
    import requests

    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You reformat dictated speech. Apply the user's instruction "
                        "to the transcript and output ONLY the resulting text, with "
                        "no preamble, quotes or commentary."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Instruction: {instruction}\n\nTranscript:\n{text}",
                },
            ],
        },
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _anthropic_rewrite(text: str, instruction: str, model: str, api_key: str) -> str:
    import requests

    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "max_tokens": 2000,
            "temperature": 0.2,
            "system": (
                "You reformat dictated speech. Apply the user's instruction to the "
                "transcript and output ONLY the resulting text, with no preamble, "
                "quotes or commentary."
            ),
            "messages": [
                {
                    "role": "user",
                    "content": f"Instruction: {instruction}\n\nTranscript:\n{text}",
                }
            ],
        },
        timeout=60,
    )
    resp.raise_for_status()
    parts = resp.json().get("content", [])
    return "".join(p.get("text", "") for p in parts).strip()


def format_text(text: str, profile: Dict, cfg: Dict) -> str:
    """Apply a profile's formatting. Always returns *something* usable.

    Any LLM error degrades gracefully to the locally-cleaned transcript so the
    user never loses their dictation to a network blip.
    """
    if not text:
        return text

    result = text
    if profile.get("local_clean") or profile.get("formatter") == "none":
        result = local_clean(result)

    formatter = profile.get("formatter", "none")
    instruction = (profile.get("instructions") or "").strip()
    if formatter == "none" or not instruction:
        return result

    try:
        if formatter == "openai":
            key = secrets_store.get_key("openai")
            if not key:
                return result
            return _openai_rewrite(
                result, instruction, cfg.get("openai_model_format", "gpt-4o-mini"), key
            )
        if formatter == "anthropic":
            key = secrets_store.get_key("anthropic")
            if not key:
                return result
            return _anthropic_rewrite(
                result, instruction, cfg.get("anthropic_model", "claude-3-5-haiku-latest"), key
            )
    except Exception:
        # Never lose the dictation to a failed rewrite.
        return result
    return result
