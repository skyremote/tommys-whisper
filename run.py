"""PyInstaller entry script. Keeps the frozen exe's entry point trivial and
captures any startup crash to a log file (a windowed app has no console)."""

import sys
import traceback


def _log_crash(exc: BaseException) -> None:
    try:
        from tommys_whisper.config import localdata_dir

        path = localdata_dir() / "last_error.log"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("".join(traceback.format_exception(exc)))
    except Exception:
        pass


def main() -> None:
    from tommys_whisper.app import main as app_main

    app_main()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        _log_crash(exc)
        raise
