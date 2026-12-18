
from __future__ import annotations

from collections import deque
import json
from datetime import datetime
from pathlib import Path


class SessionMemory:
    def __init__(self, max_messages: int = 12) -> None:
        self.max_messages = max(1, max_messages)
        self.messages = deque(maxlen=self.max_messages)
        self.command_history = []

    def add(self, role: str, content: str) -> None:
        self.messages.append({
            "role": role,
            "content": content
        })

    def remember_command(self, command: str) -> None:
        self.command_history.append(command)
        self.add("user", command)

    def transcript(self) -> list[dict[str, str]]:
        return list(self.messages)


class StructuredMemory:
    """Small persistent memory store without storing credentials."""

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path
        self.entries: dict[str, dict[str, str]] = self._load()

    def set(self, key: str, value: str) -> None:
        key = key.strip().lower()
        if not key or not value:
            return
        if any(marker in value.lower() for marker in ("password", "api key", "secret", "token")):
            raise ValueError("Sensitive credentials must not be stored in memory")
        self.entries[key] = {"value": value.strip(), "updated_at": datetime.now().isoformat()}
        self._save()

    def get(self, key: str) -> str | None:
        entry = self.entries.get(key.strip().lower())
        return entry["value"] if entry else None

    def delete(self, key: str) -> bool:
        removed = self.entries.pop(key.strip().lower(), None)
        if removed is not None:
            self._save()
        return removed is not None

    def list_entries(self) -> dict[str, dict[str, str]]:
        return dict(self.entries)

    def clear(self) -> None:
        self.entries.clear()
        self._save()

    def _load(self) -> dict[str, dict[str, str]]:
        if not self.file_path.exists():
            return {}
        try:
            data = json.loads(self.file_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, OSError):
            return {}

    def _save(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.file_path.write_text(json.dumps(self.entries, indent=2), encoding="utf-8")
