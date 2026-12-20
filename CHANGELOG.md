# Changelog

## 0.5.1

- Added a named Windows shutdown signal and running-process marker so setup can request a graceful close and wait for JARVIS, including its tray and voice worker, before replacing files.
- Made upgrades and uninstall detect a running legacy JARVIS process at the selected install path and stop with a clear retry instruction instead of attempting to overwrite a locked executable.
- Added isolated installer coverage for upgrade-version metadata, running tray shutdown, installed executable integrity, retained user memory, uninstall, and reinstall.

## 0.5.0

- Redesigned the native desktop UI as a multi-page command center with a live neural visualization, status indicators, system telemetry, and responsive side rail.
- Connected chat, voice transcript, app discovery, file search, folder creation, and system monitor controls to the existing assistant and PC-control backends.
- Added live provider, network, active-application, and recent-activity details.

## 0.4.0

- Improved voice command handling, conversational follow-up, and bilingual Bengali/English routing.
- Added configurable recognition, speech output, voice settings, and explicit desktop-action confirmations.

## 0.3.0

- Added native Tkinter desktop app with a system-tray lifecycle.
- Added offline Vosk "Hey JARVIS" wake detection and English command transcription.
- Added separate, opt-in microphone, wake-on-launch, Windows startup, background-on-close, and PC-control settings.
- Added user-scoped standalone PyInstaller build and Inno Setup installer configuration.
- Added delayed shutdown/restart cancellation and desktop installation/troubleshooting docs.

## 0.2.0

- Added lazy microphone and text-to-speech initialization.
- Added path defaults and safe example configuration.
- Added structured persistent memory with credential rejection.
- Added OpenAI-compatible provider environment variables.
- Added approved terminal-command allowlisting and activity logging.
- Added emergency-stop command.
- Added a lightweight Flask dashboard and status API.
- Added unit tests and project documentation.
