# Developer Guide

## Run Checks

```cmd
python -m compileall -q jarvis main.py tests
python -m pytest -q
python main.py --once "what time is it"
python main.py --ui
python main.py --self-check
```

## Structure

`jarvis/assistant.py` orchestrates services. `ai.py` contains knowledge and providers, `speech.py` handles input and output, `system_control.py` contains Windows automation, `memory.py` manages session and persistent memory, and `web_app.py` provides the dashboard API.
