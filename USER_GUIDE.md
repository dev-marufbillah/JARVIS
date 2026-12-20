# User Guide

## Text and Voice

- `python main.py --text`: interactive text mode.
- `python main.py --once "command"`: one command and exit.
- `python main.py`: voice mode.
- `python main.py --ui`: local dashboard.

Example English commands include "open Chrome", "open VS Code", "create a folder called Projects", "open file report.pdf", "find file budget", "take screenshot", "type hello in Notepad", "tell me my RAM usage", "explain recursion", and "help me write Python code". Bengali commands for common PC actions include "ক্রোম খোলো", "ফোল্ডার তৈরি করো Projects", and "র‍্যাম কত". Bengali command recognition requires enabling online Google recognition; the current local Vosk model recognizes English only.

Say "Hey JARVIS" to begin. You can say the wake phrase and first command together, then continue with follow-up sentences without repeating the wake phrase. The conversation ends after its configurable idle timeout or when you say "goodbye" or "end conversation".

The Voice page controls language, conversation timeout, voice gender, speech speed, and volume. Bengali speech output requires online Edge TTS or a Bengali Windows speech voice. Enabling online services sends the relevant command audio or response text to the provider.

## Safety

Deletion, shutdown, restart, sleep, scripts, and terminal commands require confirmation when confirmation is enabled. The terminal runner only accepts an approved command allowlist. Use "emergency stop" to activate the fail-safe state.
