# Architecture

JARVIS uses a service-oriented CLI and local web UI. The assistant normalizes input, routes commands, delegates to specialized managers, and returns a response. Voice input and output initialize lazily to keep text mode and startup lightweight.

The Ollama provider is local by default. An OpenAI-compatible provider can be selected through `JARVIS_AI_PROVIDER=openai-compatible`, `JARVIS_API_URL`, `JARVIS_API_KEY`, and `JARVIS_MODEL`.

The UI is a Flask application bound to loopback only. It is suitable for local desktop use and avoids a heavyweight GUI dependency.

The installed desktop application uses the standard-library Tkinter GUI and `pystray`; PyInstaller packages it as a 64-bit one-folder Windows app and Inno Setup produces a per-user installer with a registered uninstaller and shortcuts. The Vosk small English model provides offline wake and command recognition. Registry startup registration, microphone use, tray background-on-close, and PC automation each require separate user opt-in. Packaged configuration and writable data live under `%APPDATA%\JARVIS`, not the installation directory.
