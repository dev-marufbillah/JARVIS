# JARVIS Desktop Voice Assistant

JARVIS is a Python-based Windows voice assistant for AK. It continuously listens for commands, accepts natural language, speaks replies, controls apps, files, browser actions, media keys, system actions, uses a small offline knowledge brain, and can connect to a local Ollama language model for ChatGPT-style answers without an API key.

## Project Structure

```text
.
|-- main.py
|-- config.json
|-- requirements.txt
|-- README.md
|-- data/
|   |-- .gitkeep
|   |-- brain.json
|-- jarvis/
|   |-- __init__.py
|   |-- ai.py
|   |-- assistant.py
|   |-- commands.py
|   |-- config.py
|   |-- main.py
|   |-- memory.py
|   |-- productivity.py
|   |-- safety.py
|   |-- speech.py
|   |-- system_control.py
|   |-- utils.py
```

## Installation

1. Install Python 3.10 or newer.
2. Install Microsoft C++ Build Tools if `PyAudio` fails to install.
3. Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

4. Install dependencies:

```powershell
pip install -r requirements.txt
```

If you already installed dependencies before the speed update, run this once:

```powershell
pip install pyttsx3
```

5. Optional Porcupine wake engine: set your Picovoice access key:

```powershell
$env:PORCUPINE_ACCESS_KEY="your_picovoice_key_here"
```

If no Porcupine key is configured, JARVIS uses `speech_recognition` wake-word detection.

## Advanced Local AI Brain

For broad ChatGPT-style answers without an API key, install Ollama and download a local model:

```powershell
winget install Ollama.Ollama
ollama pull llama3.2:3b
ollama serve
```

Then run JARVIS:

```powershell
python main.py
```

Useful checks:

```text
Jarvis brain status
Jarvis explain quantum computing
Jarvis write a Python function for factorial
Jarvis prepare me for a technical interview
```

For a stronger brain on a laptop with more RAM, edit `config.json` and change `local_model` to a larger model you have pulled in Ollama, such as `llama3.1:8b` or `mistral:7b`.

## Speed And Recognition

JARVIS is configured for fast command execution:

- `pyttsx3` is used for offline speech replies because it is faster than online Edge TTS.
- Ollama is used only for real questions such as `what is`, `explain`, `write`, `solve`, or `prepare`.
- Command replies are short so JARVIS can get back to listening quickly.
- The terminal prints `Heard: ...` so you can see what speech recognition understood.

If recognition is poor:

```text
Speak closer to the microphone.
Say short commands: open Chrome.
Check the terminal line that starts with Heard.
Reduce background noise.
```

JARVIS is now always listening, so you do not need to say `Jarvis` first. It still accepts `Jarvis` if you say it. It also cleans common mishears like `crome`, `power shell`, `you tube`, `note pad`, and `tax manager`. If he misses speech several times, the terminal asks you to type the command so you can still control the assistant while tuning the microphone.

Quick microphone test:

```powershell
python main.py
```

Say:

```text
open notepad
```

Then check the terminal:

```text
Heard: open notepad
JARVIS: Opening notepad, AK.
```

If `Heard:` is wrong, fix your Windows input microphone from Settings > System > Sound > Input, then try again.

Best Windows microphone settings:

```text
Settings > System > Sound > Input
Choose the correct microphone
Increase input volume
Run Start test and confirm the bar moves clearly
Reduce fan and background noise
Keep the laptop microphone close to you
```

If replies are still slow, edit `config.json`:

```json
"use_local_llm": false
```

That disables Ollama answers and keeps JARVIS focused on fast laptop control.

## Run Guide

```powershell
python main.py
```

Text-only test mode, useful when the microphone is not reliable:

```powershell
python main.py --text
```

Text mode also works before audio packages are fully installed, so use it first if voice startup fails.

Single-command test:

```powershell
python main.py --once "open notepad"
```

Say directly. Wake word is optional because always-listening mode is enabled:

```text
open Chrome
search Python tutorials on YouTube
create a folder called robotics
tell me CPU usage
take note buy milk
read notes
remind me submit assignment
list reminders
add todo finish resume
complete todo resume
go to off mode
wake up
Jarvis
list apps
find app chrome
learn robotics means robotics is the science of building intelligent machines
what is robotics
```

Saying only `Jarvis` now replies with `Yes, AK. I am listening.` It will not send JARVIS offline. Off mode only triggers for exact commands such as `go to off mode`, `off mode`, or `stop listening`.

## Safety

Risky actions require voice confirmation:

```text
Jarvis delete Downloads folder
JARVIS: AK, this action may affect your system. Do you want me to continue?
```

JARVIS only continues if it hears a configured confirmation word such as "yes", "confirm", or "proceed".

## App Recognition

JARVIS now recognizes applications from:

- aliases in `config.json`
- Windows Start Menu shortcuts
- desktop shortcuts
- executables available in `PATH`
- Windows registry `App Paths`

If an app still does not open, add it manually to the `apps` section in `config.json`.

Example:

```json
"photoshop": "C:/Program Files/Adobe/Adobe Photoshop 2024/Photoshop.exe"
```

## Offline Brain

JARVIS no longer asks for an OpenAI API key. The local brain uses `data/brain.json`, `jarvis/ai.py`, and optional Ollama.

Teach JARVIS new answers by voice:

```text
Jarvis learn robotics means robotics is the science of building intelligent machines
Jarvis what is robotics
Jarvis forget robotics
Jarvis list knowledge
```

## Configuration

Edit `config.json` to change:

- assistant/user names
- wake/off-mode phrases
- Edge TTS voice
- app aliases
- safety keywords
- data file locations

## How To Add New Commands

1. Open `jarvis/commands.py`.
2. Add a new `if` block in `CommandRouter.handle`.
3. Put the implementation in the most relevant module, such as `system_control.py` or `productivity.py`.
4. Return a short spoken response string.

Example:

```python
if "open github" in text:
    return self.system.open_website("https://github.com")
```

For dangerous commands, call `self.safety.confirm(...)` before execution.
