# Installation

For the standalone graphical Windows build and its installer, see [WINDOWS_INSTALLATION.md](./WINDOWS_INSTALLATION.md).

## Windows

1. Install Python 3.12 and Git.
2. Open Command Prompt in the JARVIS folder.
3. Create and activate an environment:
   ```cmd
   py -3.12 -m venv .venv
   .venv\Scripts\activate.bat
   pip install -r requirements.txt
   ```
4. Copy `config.example.json` to `config.json` and edit local preferences.
5. Install Ollama and pull the configured model if local AI is desired:
   ```cmd
   ollama pull qwen2.5:0.5b
   ```

## Start

```cmd
python main.py --text
python main.py --once "what time is it"
python main.py --ui
python main.py
```
