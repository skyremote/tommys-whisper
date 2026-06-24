"""Post-transcription text rules: the Dictionary and Snippets features.

  * Dictionary - word/phrase corrections applied case-insensitively while
    preserving the surrounding text. Great for names and jargon the model keeps
    getting wrong (e.g. "navaigate" -> "NavAIgate").
  * Snippets   - trigger phrases that expand to longer canned text
    (e.g. "my email" -> "tommy@example.com").

Both are plain data in config.json so the dashboard can edit them live, and both
run after formatting, just before the text is delivered.
"""

from __future__ import annotations

import re
from typing import Dict, List


def _apply_pairs(text: str, pairs: List[Dict[str, str]], key_from: str, key_to: str) -> str:
    for pair in pairs or []:
        src = (pair.get(key_from) or "").strip()
        dst = pair.get(key_to) or ""
        if not src:
            continue
        # Word-boundary, case-insensitive replace.
        pattern = re.compile(r"\b" + re.escape(src) + r"\b", flags=re.IGNORECASE)
        text = pattern.sub(dst, text)
    return text


def apply(text: str, cfg: Dict) -> str:
    if not text:
        return text
    text = _apply_pairs(text, cfg.get("dictionary", []), "from", "to")
    text = _apply_pairs(text, cfg.get("snippets", []), "trigger", "expand")
    return text
