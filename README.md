# Tommy's Whisper

A fast, **local-first dictation app for Windows**. Press a hotkey, talk, and your
words are transcribed **on your own GPU** and pasted straight into whatever you're
typing into — plus copied to your clipboard. No subscription, no cloud required.

Think SuperWhisper / Wispr Flow, but offline by default and open source.

- **Local transcription** on your NVIDIA GPU via `faster-whisper` (CUDA). Built and
  tuned for an RTX 4090 — near-instant, fully offline.
- **Push-to-talk _and_ toggle** — switch live from the tray or Settings.
- **Auto-paste + clipboard** — text lands in the focused field and your clipboard.
- **Profiles with custom instructions** — e.g. an "Email" profile that rewrites your
  dictation into a clean email. Rewriting can use OpenAI or Claude (optional keys);
  transcription stays local unless you choose otherwise.
- **Dictionary & Snippets** — fix names/jargon and expand trigger phrases.
- **Re-transcribe history** — re-run any past clip through a different model.
- **Beautiful dashboard** — light & dark mode, native Windows feel.
- **Starts on login**, lives in the system tray.

> Note: transcription is local (or OpenAI). **Anthropic/Claude has no speech-to-text
> API**, so Claude is only used to *format* a transcript, never to transcribe it.

---

## Install (the easy way)

1. Go to the [**Releases**](../../releases) page.
2. Download **`TommysWhisper-Setup.exe`** from the latest release.
3. Double-click it and follow the installer. That's it — no Python, no terminal.
4. On first launch the dashboard opens. The app adds itself to the system tray and
   starts automatically each time you log in.

> Don't see a release yet? The installer is built automatically by GitHub Actions.
> Push a tag (`git tag v0.1.0 && git push --tags`) or download the
> **TommysWhisper-Setup** artifact from the latest
> [Actions run](../../actions).

### Requirements
- **Windows 10 or 11** (64-bit).
- An **NVIDIA GPU** is strongly recommended (RTX 4090 is the reference machine).
  Without one it still works, falling back to CPU automatically — just slower.
- The **Microsoft Edge WebView2 runtime** powers the dashboard. It's pre-installed
  on virtually all Windows 10/11 machines; if missing, grab it
  [here](https://developer.microsoft.com/microsoft-edge/webview2/).

The first time you use a model it downloads once (a few hundred MB) to your AppData
folder, then runs **entirely offline** thereafter.

---

## How to use

1. Put your cursor where you want text to appear.
2. Press the hotkey (**F9** by default):
   - **Toggle mode:** tap to start, tap again to stop.
   - **Push-to-talk mode:** hold while you speak, release to finish.
3. Your speech is transcribed locally and pasted in — and copied to your clipboard.

Open the dashboard any time from the **tray icon** (left-click) to see your stats,
recent transcriptions, and to customise everything.

### Profiles
A profile bundles a transcription model with optional **custom instructions** that
rewrite what you said. Ships with **Raw**, **Tidy**, **Email**, and **Prompt for AI**.
Switch the active profile from the top bar or the tray. Create your own under
**Personalization**.

### Dictionary & Snippets
- **Dictionary** — corrections applied to every transcript (e.g. `navaigate → NavAIgate`).
- **Snippets** — a trigger phrase expands to longer text (e.g. `my email → tommy@example.com`).

### Optional API keys
Everything works offline. If you want cloud transcription (OpenAI) or LLM rewriting
(OpenAI / Claude), add your key under **Settings**. Keys are stored locally in the
Windows Credential Manager, never in plain config and never committed.

---

## Build from source

You only need this if you want to develop or build the installer yourself.

```bash
git clone https://github.com/skyremote/tommys-whisper
cd tommys-whisper
python -m pip install -r requirements.txt
python -m tommys_whisper          # run it directly
```

Build the standalone exe + installer (on Windows):

```powershell
pip install pyinstaller
python assets/make_icon.py
pyinstaller build/tommys_whisper.spec --noconfirm
choco install innosetup -y
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" build\installer.iss
# installer\TommysWhisper-Setup.exe
```

CI does all of this for you — see `.github/workflows/build.yml`.

---

## Troubleshooting

- **Nothing pastes** — make sure the target app accepts Ctrl+V. The text is always on
  your clipboard as a fallback.
- **It's using the CPU, not the GPU** — confirm you have an NVIDIA GPU and current
  drivers. Force it in **Settings → Compute device → CUDA**.
- **It crashed on startup** — check `%LOCALAPPDATA%\TommysWhisper\last_error.log`.
- **Hotkey clashes with something** — change it in **Settings**; pick a key you don't
  use while typing (F-keys, ScrollLock, Pause are good choices).

---

## Tech, at a glance

`faster-whisper` (CTranslate2/CUDA) for speech-to-text · `pywebview` (WebView2) for the
dashboard · `pystray` for the tray · `pynput` for the global hotkey · packaged with
PyInstaller, installer by Inno Setup. Architecture notes live in `CLAUDE.md` /
`AGENTS.md`.

## Licence

MIT — see [LICENSE](LICENSE). Do what you like with it.
