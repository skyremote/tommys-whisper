# Tommy's Whisper — guide for Claude Code / AI agents

A local-first Windows dictation app. This file orients an AI agent (Claude Code,
Codex, etc.) working in the repo. Keep it current when the architecture changes.

## What it is
Press a global hotkey → record mic → transcribe locally on an NVIDIA GPU
(`faster-whisper`/CUDA) → optionally rewrite via an LLM profile → paste into the
focused window + copy to clipboard. A WebView2 dashboard handles all settings and
customisation. Runs from the system tray and starts on login.

## Golden rules
- **Offline-first.** The app must work with no network and no API keys. Cloud
  (OpenAI/Anthropic) is strictly opt-in and must degrade gracefully when absent.
- **Never lose a dictation.** Any formatting/LLM/network error falls back to the
  locally-cleaned transcript. See `format_text.format_text`.
- **Anthropic cannot transcribe.** Claude is formatting-only. Don't wire it to audio.
- **Windows is the target.** Code must still *import* on macOS/Linux for dev (guard
  Windows-only calls with `os.name == "nt"`), but runtime features assume Windows.
- **No telemetry.** Nothing leaves the machine except calls the user explicitly
  configured (their own OpenAI/Anthropic key).

## Architecture (package `tommys_whisper/`)
| Module | Responsibility |
|---|---|
| `app.py` | Entry point; wires controller + hotkeys + tray + dashboard; threading model. |
| `controller.py` | The brain: owns config + recorder; the capture→transcribe→format→post-process→paste→history pipeline. |
| `config.py` | Config + profiles + on-disk paths (AppData). Defaults live here. |
| `audio.py` | Mic capture (sounddevice), WAV save/load. |
| `transcribe.py` | STT engines: `LocalEngine` (faster-whisper/CUDA) + `OpenAIEngine`. Model name → repo map. |
| `format_text.py` | Local cleaner + optional OpenAI/Anthropic rewrite per profile. |
| `post_process.py` | Dictionary (word fixes) + Snippets (trigger expansion). |
| `output.py` | Clipboard copy + Ctrl+V paste. |
| `history.py` | Per-clip WAV+JSON store; list/get/update/delete/prune; re-transcribe source. |
| `hotkeys.py` | Global hotkey via pynput; push-to-talk **and** toggle modes. |
| `stats.py` | Dashboard stats: time saved, WPM, day streak (from history). |
| `cuda_setup.py` | Adds bundled NVIDIA cuBLAS/cuDNN DLLs to the search path; CUDA detection. |
| `secrets_store.py` | API keys via OS keyring (fallback file). |
| `autostart.py` | HKCU\...\Run registration (`--hidden`). |
| `sounds.py` | winsound start/stop/done/error cues. |
| `tray.py` | pystray icon + menu (open, dictate, mode, profile, autostart, quit). |
| `dashboard.py` | pywebview window + `Api` (the JS↔Python bridge). Window hides on close. |
| `webui/` | The dashboard front-end: `index.html`, `styles.css`, `app.js`, `icons.js`. Vanilla, no build step. |

### Threading
Main thread runs the pywebview GUI loop (blocks). pystray runs detached; pynput on
its own thread; each transcription on a worker thread. The controller is the only
shared mutable state — keep mutations there.

### The JS↔Python bridge
`webui/app.js` calls `window.pywebview.api.<method>()`. Those map 1:1 to methods on
`dashboard.Api`. If you add a UI action, add the method to `Api` and the call in
`app.js`. A `MOCK` object in `app.js` mirrors the API so `index.html` previews in a
plain browser (no backend).

## Build & run
- Run: `python -m tommys_whisper` (add `--hidden` to start minimised to tray).
- Package: `pyinstaller build/tommys_whisper.spec` → `dist/TommysWhisper/`.
- Installer: Inno Setup `build/installer.iss` → `installer/TommysWhisper-Setup.exe`.
- CI: `.github/workflows/build.yml` (Linux logic smoke test + Windows build/release).

## Conventions
- British English in docs. No emojis in code/UI copy.
- Keep modules single-purpose and small. New customisation = data in `config.json`
  surfaced through the dashboard, not hard-coded.
- The riskiest area is **packaging the native deps** (CTranslate2, onnxruntime,
  WebView2/pythonnet, CUDA wheels). If the frozen exe fails to find a DLL, fix it in
  `build/tommys_whisper.spec` (`collect_all`) and/or `cuda_setup.py`.
