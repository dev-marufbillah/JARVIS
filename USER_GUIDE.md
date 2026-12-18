# User Guide

## Text and Voice

- `python main.py --text`: interactive text mode.
- `python main.py --once "command"`: one command and exit.
- `python main.py`: voice mode.
- `python main.py --ui`: local dashboard.

Example commands include "open chrome", "what time is it", "add todo buy milk", "take note call Alex", "git status", "system status", and "emergency stop".

## Safety

Deletion, shutdown, restart, sleep, scripts, and terminal commands require confirmation when confirmation is enabled. The terminal runner only accepts an approved command allowlist. Use "emergency stop" to activate the fail-safe state.
