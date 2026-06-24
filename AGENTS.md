# AGENTS.md — Tommy's Whisper

Instructions for coding agents (Codex, Claude Code, Cursor, etc.). This mirrors
`CLAUDE.md`; read that for the full architecture. The machine-readable summary is in
`agents.toml`.

## Project
Local-first Windows dictation app. Hotkey → record → local GPU transcription
(`faster-whisper`/CUDA) → optional LLM rewrite → paste + clipboard. WebView2
dashboard. Tray app, starts on login. Python package: `tommys_whisper/`.

## Setup
```bash
python -m pip install -r requirements.txt
python -m tommys_whisper            # run (use --hidden to start in the tray)
```

## Build
```bash
python assets/make_icon.py
pyinstaller build/tommys_whisper.spec --noconfirm      # -> dist/TommysWhisper/
# Windows installer:
ISCC.exe build/installer.iss                            # -> installer/TommysWhisper-Setup.exe
```

## Checks before you commit
- `python -m compileall tommys_whisper` must pass.
- The Linux logic smoke test in `.github/workflows/build.yml` must stay green
  (config load, `format_text.local_clean`, `post_process.apply`, `stats.compute`).
- Code must still **import** on macOS/Linux — guard Windows-only calls with
  `os.name == "nt"`.

## Hard rules
- Offline-first; cloud + API keys are opt-in and must fail gracefully.
- Never lose a dictation to a formatting/network error (fall back to clean text).
- Anthropic/Claude is **formatting only** — it cannot transcribe audio.
- No telemetry. British English. No emojis in UI copy.

## Where things live
- Pipeline: `controller.py`. STT: `transcribe.py`. Formatting: `format_text.py`.
- Customisation (profiles/dictionary/snippets/theme): `config.py` + the dashboard.
- UI: `tommys_whisper/webui/` (vanilla HTML/CSS/JS). Backend bridge: `dashboard.Api`.
- Add a UI action → add an `Api` method **and** the `app.js` call (+ `MOCK` entry).
- Packaging pain (missing DLLs) → `build/tommys_whisper.spec` + `cuda_setup.py`.
