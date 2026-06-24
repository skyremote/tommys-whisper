"""Deliver final text: copy to clipboard and (optionally) paste into the field
that currently has focus.

Paste works by putting the text on the clipboard and synthesising Ctrl+V, which
is the most reliable cross-application method on Windows.
"""

from __future__ import annotations

import time


def copy_to_clipboard(text: str) -> None:
    try:
        import pyperclip

        pyperclip.copy(text)
    except Exception:
        pass


def paste_active() -> None:
    """Synthesise Ctrl+V into the focused window."""
    try:
        from pynput.keyboard import Controller, Key

        kb = Controller()
        time.sleep(0.05)  # let the user's key-release settle first
        kb.press(Key.ctrl)
        kb.press("v")
        kb.release("v")
        kb.release(Key.ctrl)
    except Exception:
        pass


def deliver(text: str, paste: bool = True) -> None:
    if not text:
        return
    copy_to_clipboard(text)
    if paste:
        paste_active()
