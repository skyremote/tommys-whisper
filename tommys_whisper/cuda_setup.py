"""Make the bundled NVIDIA CUDA runtime (cuBLAS + cuDNN) discoverable.

faster-whisper / CTranslate2 need cuBLAS and cuDNN DLLs at runtime. We ship them
as the `nvidia-cublas-cu12` / `nvidia-cudnn-cu12` pip wheels so the end user does
NOT install the CUDA toolkit. This module adds those DLL directories to the
Windows DLL search path before CTranslate2 is imported.

It is a safe no-op on non-Windows platforms and when the wheels are absent
(in which case faster-whisper falls back to CPU automatically).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import List


def _bundle_root() -> Path | None:
    """When frozen by PyInstaller, _MEIPASS holds the unpacked bundle root."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return None


def _candidate_dirs() -> List[Path]:
    dirs: List[Path] = []

    # 1) Installed as wheels in site-packages (dev runs / non-frozen).
    try:
        import nvidia  # type: ignore

        nv_root = Path(nvidia.__file__).resolve().parent
        dirs.extend(nv_root.glob("*/bin"))
    except Exception:
        pass

    # 2) Frozen bundle: PyInstaller drops the wheels under <bundle>/nvidia/*/bin.
    bundle = _bundle_root()
    if bundle is not None:
        dirs.extend((bundle / "nvidia").glob("*/bin"))
        dirs.append(bundle)  # ctranslate2 native libs often live at the root

    return [d for d in dirs if d.is_dir()]


def prepare_cuda() -> None:
    """Register bundled CUDA DLL directories. No-op off Windows."""
    if os.name != "nt":
        return
    for d in _candidate_dirs():
        try:
            os.add_dll_directory(str(d))
        except (OSError, AttributeError):
            # add_dll_directory only exists on Windows 3.8+; ignore failures.
            pass
        # Belt and braces for libraries that still read PATH.
        os.environ["PATH"] = str(d) + os.pathsep + os.environ.get("PATH", "")


def cuda_available() -> bool:
    """Best-effort check whether CTranslate2 can see a CUDA device."""
    try:
        import ctranslate2  # type: ignore

        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False
