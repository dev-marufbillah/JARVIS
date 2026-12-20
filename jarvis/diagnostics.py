from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

from jarvis.config import JarvisConfig, bundled_resource_path, default_config_path


def run_diagnostics(config: JarvisConfig) -> dict[str, Any]:
    model_path = bundled_resource_path("models/vosk-model-small-en-us-0.15")
    checks = {
        "configuration": default_config_path().is_file(),
        "vosk_package": importlib.util.find_spec("vosk") is not None,
        "offline_voice_model": (model_path / "am" / "final.mdl").is_file(),
        "speech_recognition": importlib.util.find_spec("speech_recognition") is not None,
        "pyaudio": importlib.util.find_spec("pyaudio") is not None,
        "offline_tts": importlib.util.find_spec("pyttsx3") is not None,
        "online_tts": (
            importlib.util.find_spec("edge_tts") is not None
            and importlib.util.find_spec("pygame") is not None
        ),
        "pystray": importlib.util.find_spec("pystray") is not None,
        "tkinter": importlib.util.find_spec("tkinter") is not None,
        "ollama_url_configured": bool(config.ai.get("local_url")),
        "user_data_directory_writable": _is_writable(config.path("memory_file").parent),
    }
    ai_status = _local_ai_status(config)
    return {
        "ok": all(checks.values()),
        "python": sys.version.split()[0],
        "frozen": bool(getattr(sys, "frozen", False)),
        "checks": checks,
        "ai_provider": ai_status,
        "speech_capabilities": {
            "offline_recognition": "English (bundled Vosk model)",
            "bengali_recognition": "Online Google provider required",
            "bengali_voice": "Online Edge TTS or an installed Bengali Windows voice",
        },
    }


def write_diagnostics(config: JarvisConfig) -> tuple[dict[str, Any], Path]:
    result = run_diagnostics(config)
    path = config.path("memory_file").parent.parent / "diagnostics.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result, path


def _is_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".jarvis-write-check"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _local_ai_status(config: JarvisConfig) -> dict[str, Any]:
    if config.ai.get("local_provider", "ollama") != "ollama":
        return {"provider": config.ai.get("local_provider"), "configured": True}
    chat_url = config.ai.get("local_url", "http://localhost:11434/api/chat")
    tags_url = chat_url.rsplit("/", 1)[0] + "/tags"
    try:
        with urlopen(tags_url, timeout=2) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (OSError, URLError, TimeoutError, json.JSONDecodeError):
        return {
            "provider": "ollama",
            "reachable": False,
            "model_available": False,
        }
    model = config.ai.get("local_model", "")
    available = any(
        str(item.get("name", "")) == model
        or (":" not in model and str(item.get("name", "")).startswith(model + ":"))
        for item in data.get("models", [])
    )
    return {
        "provider": "ollama",
        "reachable": True,
        "model": model,
        "model_available": available,
    }
