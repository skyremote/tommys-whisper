"""Application entry point — wires the controller, global hotkeys, tray icon and
dashboard window together and runs the event loop.

Threading model on Windows:
  * main thread      -> pywebview GUI loop (blocks until quit)
  * pystray          -> run_detached(), background thread
  * pynput listener  -> its own thread
  * transcription    -> a worker thread per recording (see controller)
"""

from __future__ import annotations

import sys

from . import cuda_setup
from .controller import Controller
from .dashboard import Dashboard
from .hotkeys import HotkeyManager
from .tray import build_tray


def main() -> None:
    hidden = "--hidden" in sys.argv

    # Make the bundled CUDA runtime discoverable before anything imports
    # CTranslate2 (lazy, but do it early and cheaply).
    cuda_setup.prepare_cuda()

    controller = Controller()
    controller.apply_autostart()

    dashboard = Dashboard(controller)
    dashboard.build()

    hotkeys = HotkeyManager(
        get_hotkey=lambda: controller.get_config().get("hotkey", {}),
        on_start=controller.start,
        on_stop=controller.stop,
        on_toggle=controller.toggle,
    )
    hotkeys.start()

    refs = {}

    def on_quit() -> None:
        try:
            hotkeys.stop()
        except Exception:
            pass
        try:
            if controller.recorder.is_recording:
                controller.recorder.stop()
        except Exception:
            pass
        try:
            icon = refs.get("tray")
            if icon is not None:
                icon.stop()
        except Exception:
            pass
        dashboard.quit()

    tray = build_tray(controller, dashboard, on_quit)
    refs["tray"] = tray
    try:
        tray.run_detached()
    except Exception:
        # Some platforms can't detach; fall back to a daemon thread.
        import threading

        threading.Thread(target=tray.run, daemon=True).start()

    def on_loaded() -> None:
        if not hidden:
            dashboard.show()

    # Blocks on the main thread until the window is destroyed (Quit).
    dashboard.start(on_loaded=on_loaded)

    # Loop returned -> ensure everything is torn down.
    try:
        hotkeys.stop()
    except Exception:
        pass


if __name__ == "__main__":
    main()
