from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parents[1]
APP_NAME = "JARVIS"


def application_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path.home() / ".config"
    return base / APP_NAME


def bundled_resource_path(relative_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", ROOT_DIR))
    return base / relative_path


def default_config_path() -> Path:
    if getattr(sys, "frozen", False):
        return application_data_dir() / "config.json"
    return ROOT_DIR / "config.json"


@dataclass(frozen=True)
class JarvisConfig:
    raw: dict[str, Any]

    @property
    def assistant_name(self) -> str:
        return self.raw.get("assistant_name", "Jarvis")

    @property
    def user_name(self) -> str:
        return self.raw.get("user_name", "AK")

    @property
    def wake_word(self) -> str:
        return self.raw.get("wake_word", "jarvis").lower()

    @property
    def off_mode_command(self) -> str:
        return self.raw.get("off_mode_command", "go to off mode").lower()

    @property
    def wake_up_command(self) -> str:
        return self.raw.get("wake_up_command", "wake up").lower()

    @property
    def speech(self) -> dict[str, Any]:
        return self.raw.get("speech", {})

    @property
    def ai(self) -> dict[str, Any]:
        return self.raw.get("ai", {})

    @property
    def safety(self) -> dict[str, Any]:
        return self.raw.get("safety", {})

    @property
    def apps(self) -> dict[str, str]:
        return self.raw.get("apps", {})

    def path(self, key: str) -> Path:
        defaults = {
            "desktop": str(Path.home() / "Desktop"),
            "documents": str(Path.home() / "Documents"),
            "downloads": str(Path.home() / "Downloads"),
            "brain_file": "data/brain.json",
            "notes_file": "data/notes.txt",
            "todos_file": "data/todos.json",
            "reminders_file": "data/reminders.json",
            "memory_file": "data/memory.json",
            "activity_log": "data/activity.log",
        }
        configured = self.raw.get("paths", {}).get(key, defaults.get(key, key))
        expanded = os.path.expandvars(configured)
        path = Path(expanded)
        if not path.is_absolute():
            root = application_data_dir() if getattr(sys, "frozen", False) else ROOT_DIR
            path = root / path
        return path


def load_config(path: str | Path | None = None) -> JarvisConfig:
    config_path = Path(path) if path is not None else default_config_path()
    if not config_path.is_absolute():
        config_path = ROOT_DIR / config_path
    if not config_path.exists():
        example = bundled_resource_path("config.example.json")
        if not example.exists():
            raise FileNotFoundError(f"Configuration and example are missing: {config_path}")
        config_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(example, config_path)
    with config_path.open("r", encoding="utf-8") as file:
        return JarvisConfig(json.load(file))


def save_config(config: JarvisConfig) -> None:
    config_path = default_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(json.dumps(config.raw, indent=2), encoding="utf-8")
