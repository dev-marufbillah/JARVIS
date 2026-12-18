# Repository Audit and Roadmap

## Findings

- Text and single-command startup were unnecessarily coupled to microphone and TTS initialization.
- Configuration lacked desktop, documents, downloads, memory, notes, and activity-log path defaults.
- The terminal runner could execute an arbitrary AI-generated shell command.
- Memory was session-only and voice initialization could block startup.
- The repository had no automated tests or local UI.
- `config.json` and learned data were correctly ignored, but a safe example configuration was missing.

## Completed in this phase

- Stabilized text-mode startup with lazy microphone and voice output.
- Added safe path defaults and example configuration.
- Added persistent structured memory with credential-content rejection.
- Added an approved command allowlist and activity logging.
- Added emergency-stop handling.
- Added Ollama and OpenAI-compatible provider configuration paths.
- Added a loopback-only Flask dashboard.
- Added unit tests and core documentation.

## Remaining limitations

- Porcupine wake-word support is dependency-present but not fully wired.
- Speech recognition is online Google recognition with offline pyttsx3 output by default.
- OCR and visible-screen reading require additional platform integration.
- Full desktop packaging and installer are not yet implemented.
- Cloud provider configuration requires the user to supply a compatible URL and API key.
