"""Dashboard statistics derived from the recording history.

  * Time saved   - words / typing_wpm (minutes you'd have spent typing) minus
    the time you actually spent speaking.
  * Dictation speed - words per minute across recent clips.
  * Day streak   - consecutive days (ending today) with at least one dictation.
"""

from __future__ import annotations

import time
from datetime import date, datetime, timedelta
from typing import Dict, List

from . import history


def _word_count(text: str) -> int:
    return len((text or "").split())


def compute(typing_wpm: int = 40) -> Dict:
    entries = history.list_entries()
    total_words = 0
    total_speak_seconds = 0.0
    days = set()
    for e in entries:
        words = _word_count(e.formatted_text or e.raw_text)
        total_words += words
        total_speak_seconds += max(0.0, e.duration)
        days.add(date.fromtimestamp(e.created))

    typing_minutes = total_words / float(typing_wpm) if typing_wpm else 0.0
    speak_minutes = total_speak_seconds / 60.0
    saved_minutes = max(0.0, typing_minutes - speak_minutes)

    # Average dictation WPM (only over clips with real duration).
    wpm_samples = [
        _word_count(e.formatted_text or e.raw_text) / (e.duration / 60.0)
        for e in entries
        if e.duration and e.duration > 0.5
    ]
    avg_wpm = round(sum(wpm_samples) / len(wpm_samples)) if wpm_samples else 0

    return {
        "time_saved_minutes": round(saved_minutes),
        "time_saved_label": _human_minutes(saved_minutes),
        "wpm": avg_wpm,
        "wpm_multiple": round(avg_wpm / float(typing_wpm), 1) if avg_wpm and typing_wpm else 0,
        "streak_days": _streak(days),
        "total_words": total_words,
        "total_clips": len(entries),
    }


def _human_minutes(minutes: float) -> str:
    total = int(round(minutes))
    if total < 60:
        return f"{total}m"
    return f"{total // 60}h {total % 60}m"


def _streak(days: set) -> int:
    if not days:
        return 0
    today = date.today()
    # Streak counts back from today (or yesterday if nothing yet today).
    cursor = today if today in days else today - timedelta(days=1)
    streak = 0
    while cursor in days:
        streak += 1
        cursor -= timedelta(days=1)
    return streak
