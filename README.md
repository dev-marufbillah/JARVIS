# 🤖 JARVIS – Offline Windows Desktop Assistant

**JARVIS** is a local-first voice and text-enabled assistant for Windows. Offline voice and local Ollama AI are available; online speech recognition, Edge TTS, and cloud AI are optional and disclosed. The microphone, startup registration, and PC automation are disabled until explicitly enabled.

JARVIS can listen for the local "Hey JARVIS" wake phrase after the user enables listening, respond with text-to-speech, control applications, manage files, and use a local knowledge base. For broader natural-language questions, it can connect to **Ollama** (local LLM).

### ✨ Key Highlights

- 🎙️ **Voice & Text Input** – Speak commands or type directly
- 🧠 **Offline Knowledge Base** – JSON-powered Q&A (instant, no latency)
- 🤖 **Local AI (Optional)** – Ollama integration (llama3.2:3b) for advanced questions
- 🚀 **App Launcher** – Open Chrome, VS Code, Spotify, Word, Excel, and 15+ apps
- 📁 **File Management** – Create, delete, copy, move files and folders
- ⚙️ **System Control** – Shutdown, restart, sleep, check status, media controls
- 📝 **Productivity** – Notes, to-do lists, reminders, timers, alarms
- 🛡️ **Safety First** – Confirms dangerous operations (delete, shutdown, format)
- 💾 **Smart Memory** – Maintains conversation & command history
- ⚡ **Fast & Responsive** – Designed for quick replies and low latency
- 🔒 **Privacy-Focused** – All data stays local, no telemetry

## 📦 Tech Stack

- **Language:** Python 3.10+
- **Speech Recognition:** Vosk (offline wake phrase and English commands); Google is optional
- **Text-to-Speech:** `pyttsx3` (offline); Edge TTS is optional
- **Local LLM:** Ollama + llama3.2:3b (optional)
- **Audio:** pygame
- **Config:** JSON-based
- **Platform:** Windows 10/11

---

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.10 or newer
- Windows 10 or 11
- Microsoft C++ Build Tools (if `PyAudio` install fails)

### 2. Installation

```powershell
# Clone or download the repo
cd business\ application

# Create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### 3. Run JARVIS

```powershell
# Full voice mode (listen + speak)
python main.py

# Text-only mode (no microphone needed)
python main.py --text

# Run a single command and exit
python main.py --once "hello jarvis"

# Native Windows desktop app with system tray
python main.py --desktop
```

---

## 📖 Usage Examples

Once running, try these voice or typed commands:

**System & App Control:**
```
open chrome
open vs code
open spotify
shutdown
restart
lock screen
```

**File Management:**
```
save note
create folder documents
delete file test.txt
```

**Information & Knowledge:**
```
what is python
explain machine learning
who is alan turing
jarvis brain status
```

**Productivity:**
```
add todo buy groceries
remind me in 5 minutes
set timer 10 minutes
what's the time
what's today's date
```

**Learning:**
```
learn python is a programming language
forget python
list topics
```

---

## ⚙️ Configuration

Edit `config.json` to customize:

- **Wake Word:** Change "jarvis" to any word
- **Voice:** Select TTS voice (e.g., "en-GB-RyanNeural")
- **Speech Recognition:** Adjust listen timeout, sensitivity
- **Local LLM:** Point to different Ollama models
- **Apps:** Add or modify application shortcuts
- **Safety:** Configure confirmation words and dangerous keywords

Example config snippet:
```json
{
  "assistant_name": "Jarvis",
  "user_name": "AK",
  "wake_word": "jarvis",
  "speech": {
    "tts_engine": "pyttsx3",
    "pyttsx3_rate": 185,
    "recognition_language": "en-IN"
  },
  "ai": {
    "use_local_llm": true,
    "local_model": "llama3.2:3b"
  }
}
```

---

## 🧠 Advanced: Local LLM (Ollama)

For natural-language answers to questions like "What is quantum computing?" or "Write a Python function for factorial":

### Install & Run Ollama:

```powershell
# Install via winget
winget install Ollama.Ollama

# Download a model (first time takes a few minutes)
ollama pull llama3.2:3b

# Start Ollama server (keep running in background)
ollama serve
```

### Try Advanced Features:

```
jarvis what is artificial intelligence
jarvis explain calculus
jarvis write a python merge sort
jarvis prepare me for a technical interview
jarvis summarize the theory of relativity
```

### Upgrade Brain (Optional):

For a stronger model on machines with more RAM, edit `config.json`:
```json
"local_model": "llama3.1:8b"
```

Then pull the model:
```powershell
ollama pull llama3.1:8b
```

---

## 📁 Project Structure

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

## ⚡ Performance & Recognition Tips

JARVIS is optimized for speed:

- **pyttsx3** is used for offline TTS (faster than cloud-based alternatives)
- **Ollama** is used only for real questions (not commands)
- Command replies are short to enable fast re-listening
- Terminal shows `Heard: ...` so you can debug recognition issues

**If recognition is poor:**

1. **Adjust ambient noise threshold** in `config.json`:
   ```json
   "ambient_noise_seconds": 0.5,  // Increase for noisy environments
   "phrase_threshold": 0.35       // Lower threshold = more lenient
   ```

2. **Change recognition language** to match your accent:
   ```json
   "recognition_language": "en-US"   // or "en-GB", "en-IN", etc.
   ```

3. **Check microphone:**
   ```powershell
   python -c "import speech_recognition as sr; print(sr.Microphone.list_microphone_indexes())"
   ```

4. **Use text mode** if microphone is problematic:
   ```powershell
   python main.py --text
   ```

---

## 🛡️ Privacy & Security

✅ **No internet required** – Runs entirely offline  
✅ **No API keys** – No cloud dependency  
✅ **No telemetry** – No data collection or tracking  
✅ **Local storage** – All knowledge, notes, todos stored locally  
✅ **Optional Ollama** – If you choose local AI, it runs on your machine

**Sensitive files (NOT committed to GitHub):**
- `config.json` – Personal settings (wake words, usernames)
- `data/brain.json` – Your learned knowledge
- `.env` – Any local environment variables

These are in `.gitignore` to protect your privacy.

---

## 🧩 Module Overview

| Module | Purpose |
|--------|---------|
| `ai.py` | Knowledge base, LLM integration |
| `assistant.py` | Main orchestration loop |
| `commands.py` | Command parsing & routing |
| `config.py` | Configuration loading |
| `speech.py` | Voice input/output (microphone, TTS) |
| `system_control.py` | System operations (shutdown, restart, etc.) |
| `productivity.py` | Notes, todos, reminders, timers |
| `safety.py` | Confirmation prompts for risky ops |
| `utils.py` | Helper utilities |
| `memory.py` | Conversation & command history |

---

## 🐛 Troubleshooting

### "KeyboardInterrupt" or Assistant Exits

JARVIS is waiting for voice input. In default mode, it expects microphone input. If microphone fails, use text mode:
```powershell
python main.py --text
```

### PyAudio Installation Fails

Install Microsoft C++ Build Tools:
```powershell
winget install Microsoft.VisualStudio.BuildTools
```

Or try a pre-built wheel:
---

## 📄 License

This project is open source. Feel free to modify and distribute as needed for personal use.

---

## 🤝 Contributing

Contributions are welcome! Areas for improvement:

- Additional command handlers (email, calendar, smart home integration)
- Support for additional languages and accents
- Enhanced NLP for better command parsing
- Tests and documentation
- Performance optimizations

To contribute:
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Commit changes (`git commit -m "Add your feature"`)
4. Push to the branch (`git push origin feature/your-feature`)
5. Open a Pull Request

---

## 📧 Contact & Support

- **Author:** Akash-R-tech
- **Repository:** https://github.com/Akash-R-tech/JARVIS
- **Issues:** Report bugs and feature requests in GitHub Issues

---

## 🎯 Roadmap

- [ ] Multi-user support
- [ ] Custom voice profiles
- [ ] Integration with smart home devices (MQTT, Home Assistant)
- [ ] Cross-platform support (Linux, macOS)
- [ ] Web-based dashboard for configuration
- [ ] Advanced NLP training
- [ ] Unit tests and CI/CD

---

## 🙏 Acknowledgments

- **Ollama** – Local LLM inference
- **speech_recognition** – Voice input library
- **pyttsx3** – Offline text-to-speech
- **pygame** – Audio handling

---

**Built with ❤️ for productivity, privacy, and automation.**

## Modern Dashboard

Start the lightweight local dashboard:

```powershell
python main.py --ui
```

The dashboard runs only on `127.0.0.1:5050`. It provides chat, live system metrics, quick actions, voice status, automation boundaries, memory, and settings guidance.

## Standalone Windows Desktop App

The native, low-overhead Tkinter app has a futuristic dark dashboard, system tray, optional startup, offline "Hey JARVIS" wake detection, follow-up conversation turns, configurable English/Bengali online recognition, configurable male/female speech, PC-control permission gates, and user-managed memory. Microphone, startup, background-on-close, online speech, and PC control are opt-in. The bundled Vosk model is English-only; Bengali recognition requires online Google speech recognition, and Bengali speech output requires online Edge TTS or a Bengali Windows speech voice. See [WINDOWS_INSTALLATION.md](./WINDOWS_INSTALLATION.md) and [TROUBLESHOOTING.md](./TROUBLESHOOTING.md).

To build the installer from source on Windows, install Inno Setup 7 (or 6) and run `.\scripts\build_windows.ps1`. The executable installer is produced at `dist\installer\JARVIS-Setup-0.5.1.exe`.
