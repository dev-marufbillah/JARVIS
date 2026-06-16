from __future__ import annotations

import re

from jarvis.ai import AIAssistant
from jarvis.productivity import ProductivityManager
from jarvis.safety import SafetyManager
from jarvis.system_control import SystemController
from jarvis.utils import normalize, strip_prefix


class CommandRouter:
    def __init__(
        self,
        system: SystemController,
        productivity: ProductivityManager,
        ai: AIAssistant,
        safety: SafetyManager,
    ) -> None:
        self.system = system
        self.productivity = productivity
        self.ai = ai
        self.safety = safety

    def handle(self, command: str) -> str:
        text = normalize(command)
        text = strip_prefix(text, "jarvis")

        if not text:
            return "I am listening, AK."

        if text in {"hello", "hi", "hey"}:
            return "Online and ready, AK."

        if text in {"hear me", "can you hear me", "are you hearing me", "hi hear me"}:
            return "Yes, AK. I can hear you."

        if text.startswith("jarvis "):
            text = strip_prefix(text, "jarvis")

        if text.startswith("learn ") and " means " in text:
            topic, answer = text.removeprefix("learn ").split(" means ", 1)
            return self.ai.learn(topic, answer)

        if text.startswith("remember ") and " means " in text:
            topic, answer = text.removeprefix("remember ").split(" means ", 1)
            return self.ai.learn(topic, answer)

        if text.startswith("forget "):
            return self.ai.forget(text.removeprefix("forget ").strip())

        if "what do you know" in text or "list brain" in text or "list knowledge" in text:
            return self.ai.list_topics()

        if "brain status" in text or "ai status" in text or "language brain" in text:
            return self.ai.brain_status()

        if text in {"list apps", "show apps", "detected apps", "what apps can you open"}:
            return self.system.list_apps()

        if text.startswith("find app ") or text.startswith("search app "):
            query = text.replace("find app", "", 1).replace("search app", "", 1).strip()
            return self.system.find_apps(query)

        if text in self.system.app_index:
            return self.system.open_app(text)

        if text in {"open youtube", "youtube", "start youtube", "launch youtube"}:
            return self.system.open_website("https://youtube.com")

        if text.startswith("open website "):
            return self.system.open_website(text.removeprefix("open website ").strip())

        if text.startswith(("open ", "launch ", "start ")):
            for verb in ("open ", "launch ", "start "):
                if text.startswith(verb):
                    target = text.removeprefix(verb).strip()
                    break
            if "." in target or target.startswith(("http", "www")):
                return self.system.open_website(target)
            if any(word in target for word in ("file", "folder", "pdf", "document")):
                return self.system.open_file_or_folder(_clean_file_query(target))
            return self.system.open_app(target)

        if text.startswith(("close ", "stop ", "exit ")):
            target = text
            for verb in ("close ", "stop ", "exit "):
                target = target.removeprefix(verb)
            target = target.strip()
            return self.system.close_app(target)

        if "alt tab" in text or "switch app" in text or "switch window" in text:
            return self.system.switch_apps()

        if "minimize" in text:
            return self.system.minimize_window()

        if "maximize" in text:
            return self.system.maximize_window()

        if text.startswith(("search google for ", "search for ")):
            query = text.replace("search google for ", "", 1).replace("search for ", "", 1).strip()
            return self.system.google_search(query)

        if text.startswith("google "):
            return self.system.google_search(text.removeprefix("google ").strip())

        if "search" in text and "youtube" in text:
            query = text.replace("search", "").replace("on youtube", "").replace("youtube", "").strip()
            return self.system.youtube_search(query)

        if text.startswith("search "):
            return self.system.google_search(text.removeprefix("search ").strip())

        if "play" in text and "youtube" in text:
            query = text.replace("play", "").replace("on youtube", "").replace("youtube", "").strip()
            return self.system.youtube_search(query)

        if text.startswith("read page title "):
            return self.system.read_page_title(text.removeprefix("read page title ").strip())

        if text.startswith("read title of "):
            return self.system.read_page_title(text.removeprefix("read title of ").strip())

        if text.startswith("type "):
            return self.system.type_text(text.removeprefix("type ").strip())

        if text.startswith("press "):
            return self.system.press_shortcut(text.removeprefix("press ").strip())

        if "click" == text or text.startswith("click "):
            return self.system.click()

        if text.startswith("move mouse"):
            coordinates = [int(value) for value in re.findall(r"\d+", text)[:2]]
            if len(coordinates) != 2:
                return "AK, please give me X and Y coordinates."
            return self.system.move_mouse(coordinates[0], coordinates[1])

        if "cpu" in text or "ram" in text or "battery" in text or "disk usage" in text or "system status" in text:
            return self.system.system_status()

        if "network" in text or "wifi status" in text or "wi-fi status" in text:
            return self.system.network_status()

        if "volume up" in text:
            return self.system.volume("up")

        if "volume down" in text:
            return self.system.volume("down")

        if "mute" in text:
            return self.system.mute()

        if "pause" in text or "play music" in text or text == "play":
            return self.system.media_key("playpause")

        if "next track" in text or "next song" in text:
            return self.system.media_key("nexttrack")

        if "previous track" in text or "previous song" in text:
            return self.system.media_key("prevtrack")

        if "what time" in text or text == "time" or "tell time" in text:
            return self.productivity.time_now()

        if "date" in text or "what day" in text:
            return self.productivity.date_today()

        if text.startswith("take note "):
            return self.productivity.take_note(text.removeprefix("take note ").strip())

        if text.startswith("note "):
            return self.productivity.take_note(text.removeprefix("note ").strip())

        if "read notes" in text:
            return self.productivity.read_notes()

        if text.startswith("add todo ") or text.startswith("add to do "):
            task = text.replace("add todo", "", 1).replace("add to do", "", 1).strip()
            return self.productivity.add_todo(task)

        if "list todo" in text or "to-do list" in text or "todo list" in text:
            return self.productivity.list_todos()

        if text.startswith("complete todo ") or text.startswith("finish todo "):
            task = text.replace("complete todo", "", 1).replace("finish todo", "", 1).strip()
            return self.productivity.complete_todo(task)

        if text in {"clear todos", "clear todo list", "clear to-do list"}:
            return self.productivity.clear_todos()

        if text.startswith("set timer"):
            return self.productivity.add_timer(text)

        if text.startswith("remind me "):
            return self.productivity.add_reminder(text.removeprefix("remind me ").strip())

        if "list reminders" in text or "read reminders" in text:
            return self.productivity.list_reminders()

        if text.startswith("create folder ") or text.startswith("create a folder "):
            name = text.replace("create a folder", "", 1).replace("create folder", "", 1).replace("called", "", 1).strip()
            return self.system.create_folder(name)

        if text.startswith("find ") or text.startswith("search file "):
            query = text.replace("search file", "", 1).replace("find", "", 1).strip()
            path = self.system.find_file(query)
            return f"AK, I found {path}" if path else f"AK, I could not find {query}."

        if text.startswith("rename "):
            match = re.match(r"rename (.+?) to (.+)", text)
            if not match:
                return "AK, say rename old name to new name."
            return self.system.rename_path(match.group(1), match.group(2))

        if text.startswith("copy "):
            destination = _destination_key(text)
            query = _between_action_and_destination(text, "copy")
            return self.system.copy_path(query, destination)

        if text.startswith("move "):
            destination = _destination_key(text)
            query = _between_action_and_destination(text, "move")
            return self.system.move_path(query, destination)

        if text.startswith("delete ") or text.startswith("remove "):
            query = text.replace("delete", "", 1).replace("remove", "", 1).strip()
            if self.safety.confirm(f"Deleting {query} may permanently remove data"):
                return self.system.delete_path(query)
            return "Deletion cancelled, AK."

        if "organize downloads" in text:
            return self.system.organize_downloads()

        if text.startswith("run command "):
            command = text.removeprefix("run command ").strip()
            if self.safety.confirm(f"Running the command {command} can change your computer"):
                return self.system.run_command(command)
            return "Command cancelled, AK."

        if "open terminal" in text:
            return self.system.open_terminal()

        if text.startswith("run python "):
            script = text.removeprefix("run python ").strip()
            if self.safety.confirm(f"Running Python script {script} can change your computer"):
                return self.system.run_command(f"python {script}")
            return "Python execution cancelled, AK."

        if "git status" in text:
            return self.system.run_command("cmd /k git status")

        if "lock screen" in text:
            return self.system.lock_screen()

        if "sleep" in text:
            if self.safety.confirm("Sleep mode will pause your current session"):
                return self.system.sleep()
            return "Sleep cancelled, AK."

        if "shutdown" in text:
            if self.safety.confirm("Shutdown will close your active Windows session"):
                return self.system.shutdown()
            return "Shutdown cancelled, AK."

        if "restart" in text:
            if self.safety.confirm("Restart will close your active Windows session"):
                return self.system.restart()
            return "Restart cancelled, AK."

        return self.ai.answer(text)


def _clean_file_query(text: str) -> str:
    return (
        text.replace("file", "")
        .replace("folder", "")
        .replace("document", "")
        .replace("pdf", "")
        .strip()
    )


def _destination_key(text: str) -> str:
    for key in ("desktop", "downloads", "documents"):
        if key in text:
            return key
    return "documents"


def _between_action_and_destination(text: str, action: str) -> str:
    query = text.removeprefix(action).strip()
    for marker in (" to desktop", " to downloads", " to documents"):
        query = query.replace(marker, "")
    return query.strip()
