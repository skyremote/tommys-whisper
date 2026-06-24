"""System-tray icon and menu (pystray). Lives resident; left-click opens the
dashboard, right-click exposes quick actions: dictate, hotkey mode, profile,
autostart and quit.
"""

from __future__ import annotations

from typing import Callable

from .config import DISPLAY_NAME
from .controller import Controller


def _make_image():
    """A simple slate microphone glyph for the tray, drawn with Pillow."""
    from PIL import Image, ImageDraw

    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    accent = (79, 107, 237, 255)
    # mic capsule
    d.rounded_rectangle([25, 12, 39, 38], radius=7, fill=accent)
    # arc cradle
    d.arc([18, 20, 46, 44], start=20, end=160, fill=accent, width=4)
    # stem + base
    d.line([32, 44, 32, 52], fill=accent, width=4)
    d.line([24, 52, 40, 52], fill=accent, width=4)
    return img


def build_tray(controller: Controller, dashboard, on_quit: Callable[[], None]):
    import pystray
    from pystray import Menu, MenuItem as Item

    def _set_profile(name):
        return lambda icon, item: controller.set_active_profile(name)

    def _is_profile(name):
        return lambda item: controller.cfg.get("active_profile") == name

    def _set_mode(mode):
        return lambda icon, item: controller.set_mode(mode)

    def _is_mode(mode):
        return lambda item: controller.cfg.get("hotkey", {}).get("mode") == mode

    def _toggle_autostart(icon, item):
        controller.update(autostart=not controller.cfg.get("autostart", True))
        controller.apply_autostart()

    def profile_menu():
        for name in controller.cfg.get("profiles", {}):
            yield Item(name, _set_profile(name), checked=_is_profile(name), radio=True)

    def menu_items():
        yield Item(f"Open {DISPLAY_NAME}", lambda icon, item: dashboard.show(), default=True)
        yield Menu.SEPARATOR
        yield Item(
            lambda item: "Stop dictating" if controller.recorder.is_recording else "Dictate now",
            lambda icon, item: controller.toggle(),
        )
        yield Item(
            "Hotkey mode",
            Menu(
                Item("Toggle", _set_mode("toggle"), checked=_is_mode("toggle"), radio=True),
                Item("Push-to-talk", _set_mode("push"), checked=_is_mode("push"), radio=True),
            ),
        )
        yield Item("Profile", Menu(profile_menu))
        yield Menu.SEPARATOR
        yield Item(
            "Start on login",
            _toggle_autostart,
            checked=lambda item: controller.cfg.get("autostart", True),
        )
        yield Menu.SEPARATOR
        yield Item("Quit", lambda icon, item: on_quit())

    icon = pystray.Icon("tommys_whisper", _make_image(), DISPLAY_NAME, Menu(menu_items))

    # Wire toast notifications and menu refresh through the controller.
    controller.notify = lambda title, message: _safe_notify(icon, title, message)
    controller.add_listener(lambda: _safe_update(icon))
    return icon


def _safe_notify(icon, title, message):
    try:
        icon.notify(message, title)
    except Exception:
        pass


def _safe_update(icon):
    try:
        icon.update_menu()
    except Exception:
        pass
