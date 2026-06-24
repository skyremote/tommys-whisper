"""Run-on-login management via the Windows registry (HKCU ...\\Run).

No-op on non-Windows so the module imports cleanly during development on macOS.
"""

from __future__ import annotations

import os
import sys

from .config import AUTOSTART_KEY

_RUN_SUBKEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _command() -> str:
    """The command Windows should run at login (starts hidden in the tray)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --hidden'
    # Dev run: relaunch the module with the current interpreter.
    return f'"{sys.executable}" -m tommys_whisper --hidden'


def set_autostart(enabled: bool) -> bool:
    if os.name != "nt":
        return False
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, _RUN_SUBKEY, 0, winreg.KEY_ALL_ACCESS
        ) as key:
            if enabled:
                winreg.SetValueEx(key, AUTOSTART_KEY, 0, winreg.REG_SZ, _command())
            else:
                try:
                    winreg.DeleteValue(key, AUTOSTART_KEY)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def is_autostart() -> bool:
    if os.name != "nt":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_SUBKEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, AUTOSTART_KEY)
            return True
    except Exception:
        return False
