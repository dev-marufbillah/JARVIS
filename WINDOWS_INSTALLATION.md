# JARVIS Windows Desktop Installation

## End-user install

Run `dist\installer\JARVIS-Setup-0.5.1.exe` and follow the wizard. The installer is per-user and does not require administrator privileges. It creates a Start Menu entry and (by default) a desktop shortcut. The optional startup task is unchecked by default. Windows Apps & Features or the Start Menu uninstall entry removes the application; user settings and data are deliberately kept in `%APPDATA%\JARVIS`.

The application is a standalone 64-bit Windows build and does not require Python. It uses the existing JARVIS assistant services. The installer bundles a small English Vosk model for offline wake phrase and command recognition; first model initialization uses around 300 MB of RAM.

The setup executable is currently unsigned; Windows SmartScreen may show a publisher warning. A trusted code-signing certificate is required before public distribution to avoid that warning.

## Consent and operation

- Microphone access is off until the user presses **Start listening** and confirms.
- The default wake phrase is **Hey JARVIS** and is detected locally.
- The microphone indicator says **Listening** only while an audio capture stream is open; **Armed** means the app is ready between capture windows.
- Speech-to-text defaults to bundled, offline Vosk (English). The conversation stays open for follow-up turns until its configurable idle timeout.
- Bengali and English+Bengali speech are not supported by the bundled Vosk model. Select Google recognition and Auto/Bengali on the Voice page to send command audio to Google's online speech service after local wake detection.
- English voice output uses installed Windows SAPI voices offline. Bengali voice output requires a Bengali Windows speech voice or separately enabling online Edge TTS. Select male/female voice, speech speed, and volume on the Voice page.
- The cloud AI endpoint and model are configurable in Settings. API keys saved in Settings go to the current Windows user's Credential Manager; cloud access itself requires the user's provider account and key.
- Windows startup, wake listening on application launch, tray background-on-close, online TTS, and PC automation are all disabled by default.
- Starting at sign-in alone never turns on the microphone. To listen on launch, separately enable the explicit wake-listening setting.
- Destructive/system actions keep their existing confirmation prompt. Shutdown/restart use a 30-second delay and can be cancelled by saying "cancel shutdown" or "cancel restart".

The tray menu provides **Open**, **Start listening**, **Pause listening**, **Resume listening**, **Emergency stop**, and **Exit**. Closing the window exits unless the user enabled tray background operation.

## Upgrading or uninstalling while JARVIS is running

The installer checks for a JARVIS process at the selected install path before it changes files. For releases with the shutdown handshake, setup asks permission to signal the app; JARVIS then stops listening and speech, exits its tray icon, waits for its voice worker, and releases its running marker. Setup waits for the process to exit before replacing files. If an older release without the handshake is running, setup asks you to exit it from the tray and retry instead of forcibly terminating it or skipping locked files. A timeout or failed shutdown stops the upgrade without changing installed files. The app is offered for launch after a successful interactive install.

Upgrades and uninstall keep `%APPDATA%\JARVIS`; they do not erase settings, memory, or user data.

## Reproducible build

Install Python 3.12, then run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-build.txt
.\scripts\build_windows.ps1
```

The build script downloads the Apache-2.0 English model from the official Vosk model host and verifies its SHA-256, builds a one-folder PyInstaller app, and compiles the Inno Setup installer. Inno Setup 7 or 6 is required on the build machine; the official build is available at [jrsoftware.org/isdl.php](https://jrsoftware.org/isdl.php). The model is included in the installer, not downloaded on end-user launch.

The output is `dist\installer\JARVIS-Setup-0.5.1.exe`. Build output and the downloaded model are not committed to Git.

To exercise a per-user install, packaged self-check, and uninstall in a temporary directory:

```powershell
.\scripts\test_windows_installer.ps1
```

The installer test compiles a separate test-only AppId and temporary install path so it can safely run alongside an existing JARVIS installation. It exercises upgrades from 0.3.0/0.4.0/0.5.0 version metadata while the new build is running in the tray, verifies the executable hash and saved data, and checks uninstall/reinstall. It preserves the real startup registry value and desktop shortcuts.

## Local providers

Ollama remains an optional separate install. Install Ollama and pull the configured lightweight model (`qwen2.5:0.5b`) for local AI responses. A cloud-compatible provider requires the user's own provider URL and API key; no cloud key is bundled or required for offline wake/voice.
