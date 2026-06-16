from __future__ import annotations

import json
from datetime import datetime, timedelta

from jarvis.config import JarvisConfig
from jarvis.utils import ensure_parent


class ProductivityManager:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config
        ensure_parent(self.config.path("notes_file"))
        ensure_parent(self.config.path("todos_file"))
        ensure_parent(self.config.path("reminders_file"))

    def time_now(self) -> str:
        return f"AK, the time is {datetime.now().strftime('%I:%M %p')}."

    def date_today(self) -> str:
        return f"AK, today is {datetime.now().strftime('%A, %d %B %Y')}."

    def take_note(self, text: str) -> str:
        notes_file = self.config.path("notes_file")
        ensure_parent(notes_file)
        with notes_file.open("a", encoding="utf-8") as file:
            file.write(f"[{datetime.now().isoformat(timespec='seconds')}] {text}\n")
        return "Note saved, AK."

    def read_notes(self) -> str:
        notes_file = self.config.path("notes_file")
        if not notes_file.exists() or not notes_file.read_text(encoding="utf-8").strip():
            return "There are no notes yet, AK."
        notes = notes_file.read_text(encoding="utf-8").strip().splitlines()[-5:]
        return "AK, your latest notes are: " + " | ".join(notes)

    def add_todo(self, text: str) -> str:
        todos = self._load_json("todos_file", [])
        todos.append({"task": text, "done": False, "created_at": datetime.now().isoformat()})
        self._save_json("todos_file", todos)
        return "Task added, AK."

    def list_todos(self) -> str:
        todos = [todo for todo in self._load_json("todos_file", []) if not todo.get("done")]
        if not todos:
            return "Your to-do list is clear, AK."
        return "AK, your tasks are: " + " | ".join(todo["task"] for todo in todos[:8])

    def complete_todo(self, text: str) -> str:
        todos = self._load_json("todos_file", [])
        for todo in todos:
            if not todo.get("done") and text.lower() in todo.get("task", "").lower():
                todo["done"] = True
                todo["completed_at"] = datetime.now().isoformat()
                self._save_json("todos_file", todos)
                return f"Marked {todo['task']} complete, AK."
        return f"AK, I could not find an active task matching {text}."

    def clear_todos(self) -> str:
        todos = self._load_json("todos_file", [])
        for todo in todos:
            todo["done"] = True
            todo["completed_at"] = datetime.now().isoformat()
        self._save_json("todos_file", todos)
        return "Cleared your active to-do list, AK."

    def add_timer(self, minutes_text: str) -> str:
        minutes = self._first_number(minutes_text)
        if minutes is None:
            return "AK, tell me how many minutes the timer should run."
        due = datetime.now() + timedelta(minutes=minutes)
        reminders = self._load_json("reminders_file", [])
        reminders.append({"type": "timer", "message": "Timer complete", "due_at": due.isoformat()})
        self._save_json("reminders_file", reminders)
        return f"Timer set for {minutes} minutes, AK."

    def add_reminder(self, text: str) -> str:
        reminders = self._load_json("reminders_file", [])
        reminders.append({"type": "reminder", "message": text, "created_at": datetime.now().isoformat()})
        self._save_json("reminders_file", reminders)
        return "Reminder saved, AK."

    def list_reminders(self) -> str:
        reminders = self._load_json("reminders_file", [])
        if not reminders:
            return "You have no reminders, AK."
        latest = [reminder.get("message", "Reminder") for reminder in reminders[-8:]]
        return "AK, your reminders are: " + " | ".join(latest)

    def _load_json(self, key: str, fallback: object) -> object:
        path = self.config.path(key)
        if not path.exists():
            return fallback
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return fallback

    def _save_json(self, key: str, data: object) -> None:
        path = self.config.path(key)
        ensure_parent(path)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @staticmethod
    def _first_number(text: str) -> int | None:
        for part in text.split():
            if part.isdigit():
                return int(part)
        return None
