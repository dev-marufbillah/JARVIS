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
        response = self._route(command)
        if _is_bengali_request(command):
            return _translate_response_to_bengali(response)
        return response

    def _route(self, command: str) -> str:
        text = normalize(command)
        text = re.sub(r"^(?:please|can you|could you|would you)\s+", "", text)
        text = re.sub(r"\s+(?:please|for me)$", "", text)
        text = _translate_bengali_command(text)
        text = strip_prefix(text, "jarvis")

        if not text:
            return "I am listening, AK."

        if text in {"hello", "hi", "hey"}:
            return "Online and ready, AK."

        if text in {"hear me", "can you hear me", "are you hearing me", "hi hear me"}:
            return "Yes, AK. I can hear you."

        if text.startswith("jarvis "):
            text = strip_prefix(text, "jarvis")

        if self._requires_desktop_permission(text) and not self.safety.config.safety.get("automation_enabled", False):
            return "Desktop control is disabled. Enable PC control in JARVIS Settings before using mouse, keyboard, app, or file actions."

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
            if _is_web_target(target):
                return self.system.open_website(target)
            if re.match(r"^(?:(?:a|the) )?(?:file|folder|pdf|document)\b", target):
                return self.system.open_file_or_folder(_clean_file_query(target))
            if any(separator in target for separator in ("\\", "/")) or target.lower().endswith(
                (".txt", ".pdf", ".doc", ".docx", ".xlsx", ".png", ".jpg", ".py", ".json")
            ):
                return self.system.open_file_or_folder(target)
            return self.system.open_app(target)

        if text.startswith(("close ", "stop ", "exit ")):
            target = text
            for verb in ("close ", "stop ", "exit "):
                target = target.removeprefix(verb)
            target = target.strip()
            if not self.safety.confirm(f"Closing {target} may discard unsaved work"):
                return "Close cancelled, AK."
            return self.system.close_app(target)

        if "alt tab" in text or "switch app" in text or "switch window" in text:
            return self.system.switch_apps()

        if "minimize" in text:
            return self.system.minimize_window()

        if "maximize" in text:
            return self.system.maximize_window()

        if text.startswith(("find file ", "find a file ", "search file ", "search for file ", "search for a file ")):
            query = re.sub(r"^(?:find|search for|search) (?:a )?file\s+", "", text).strip()
            path = self.system.find_file(query)
            return f"AK, I found {path}" if path else f"AK, I could not find {query}."

        if text in {"take screenshot", "screenshot", "capture screenshot", "take a screenshot"}:
            if self.safety.confirm("A screenshot may contain private information on your desktop"):
                return self.system.take_screenshot()
            return "Screenshot cancelled, AK."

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
            typed_text = text.removeprefix("type ").strip()
            if typed_text.endswith(" in notepad"):
                typed_text = typed_text.removesuffix(" in notepad").strip()
                if not self.safety.confirm("JARVIS will open Notepad and type the requested text"):
                    return "Typing cancelled, AK."
                return self.system.type_in_notepad(typed_text)
            if not self.safety.confirm("JARVIS will type into the currently focused application"):
                return "Typing cancelled, AK."
            return self.system.type_text(typed_text)

        if text.startswith("press "):
            if not self.safety.confirm("JARVIS will send a keyboard shortcut to the active application"):
                return "Keyboard shortcut cancelled, AK."
            return self.system.press_shortcut(text.removeprefix("press ").strip())

        if "click" == text or text.startswith("click "):
            if not self.safety.confirm("JARVIS will click at the current pointer location"):
                return "Click cancelled, AK."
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
            name = text.replace("create a folder", "", 1).replace("create folder", "", 1).strip()
            name = re.sub(r"^(?:called|named)\s+", "", name)
            return self.system.create_folder(name)

        if text.startswith("find ") or text.startswith("search file "):
            query = text.replace("search file", "", 1).replace("find", "", 1).strip()
            path = self.system.find_file(query)
            return f"AK, I found {path}" if path else f"AK, I could not find {query}."

        if text.startswith("rename "):
            match = re.match(r"rename (.+?) to (.+)", text)
            if not match:
                return "AK, say rename old name to new name."
            if not self.safety.confirm(f"Renaming {match.group(1)} may affect links and references"):
                return "Rename cancelled, AK."
            return self.system.rename_path(match.group(1), match.group(2))

        if text.startswith("copy "):
            if not self.safety.confirm("Copying files may duplicate private or sensitive data"):
                return "Copy cancelled, AK."
            destination = _destination_key(text)
            query = _between_action_and_destination(text, "copy")
            return self.system.copy_path(query, destination)

        if text.startswith("move "):
            if not self.safety.confirm("Moving files changes their location"):
                return "Move cancelled, AK."
            destination = _destination_key(text)
            query = _between_action_and_destination(text, "move")
            return self.system.move_path(query, destination)

        if text.startswith("delete ") or text.startswith("remove "):
            query = text.replace("delete", "", 1).replace("remove", "", 1).strip()
            if self.safety.confirm(f"Deleting {query} may permanently remove data"):
                return self.system.delete_path(query)
            return "Deletion cancelled, AK."

        if "organize downloads" in text:
            if not self.safety.confirm("Organizing Downloads will move files into category folders"):
                return "Download organization cancelled, AK."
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
            return self.system.run_command("git status")

        if "lock screen" in text:
            if not self.safety.confirm("Locking the screen will require you to sign in again"):
                return "Lock screen cancelled, AK."
            return self.system.lock_screen()

        if "cancel shutdown" in text or "cancel restart" in text or "abort shutdown" in text:
            return self.system.cancel_shutdown()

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

    @staticmethod
    def _requires_desktop_permission(text: str) -> bool:
        if text.startswith("find app ") or text.startswith("search app "):
            return False
        prefixes = (
            "open ", "launch ", "start ", "close ", "stop ", "exit ",
            "type ", "press ", "click", "move ", "create folder ",
            "create a folder ", "rename ", "copy ", "move ", "delete ",
            "remove ", "find ", "search file ", "search for file ", "search for ", "search google for ",
            "search ", "google ", "organize downloads",
            "shutdown", "restart", "sleep", "lock screen", "alt tab",
            "switch app", "switch window", "minimize", "maximize",
            "volume ", "mute", "pause", "play music", "next track",
            "previous track",
        )
        return text.startswith(prefixes) or text in {
            "take screenshot", "screenshot", "capture screenshot", "take a screenshot",
        }


def _clean_file_query(text: str) -> str:
    query = re.sub(r"^(?:(?:a|the)\s+)?(?:file|folder|document|pdf)\s+", "", text.strip())
    return re.sub(r"^(?:called|named)\s+", "", query).strip()


def _is_web_target(target: str) -> bool:
    lowered = target.lower().strip()
    if lowered.startswith(("http://", "https://", "www.")):
        return True
    if any(separator in target for separator in ("\\", "/")):
        return False
    if lowered.endswith((".txt", ".pdf", ".doc", ".docx", ".xlsx", ".png", ".jpg", ".py", ".json")):
        return False
    return bool(re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+(?::\d+)?(?:/.*)?", lowered))


def _translate_bengali_command(text: str) -> str:
    fixed_phrases = {
        "ক্রোম খোলো": "open chrome",
        "ক্রোম চালু করো": "open chrome",
        "গুগল ক্রোম খোলো": "open chrome",
        "chrome kholo": "open chrome",
        "chrome chalu koro": "open chrome",
        "ভিএস কোড খোলো": "open vs code",
        "ভিজুয়াল স্টুডিও কোড খোলো": "open vs code",
        "vs code kholo": "open vs code",
        "স্ক্রিনশট নাও": "take screenshot",
        "একটা স্ক্রিনশট নাও": "take screenshot",
        "screenshot nao": "take screenshot",
        "র‍্যাম কত": "system status",
        "র‍্যাম ব্যবহার": "system status",
        "ram koto": "system status",
        "সিস্টেমের অবস্থা": "system status",
        "নোটপ্যাড খোলো": "open notepad",
    }
    if text in fixed_phrases:
        return fixed_phrases[text]
    if ("chrome" in text or "ক্রোম" in text) and any(
        token in text for token in ("ক্রোম", "খোলো", "চালু", "open", "খুল", "kholo")
    ):
        return "open chrome"
    if "chrome" in text and any(token in text for token in ("খোলো", "চালু করো", "kholo", "chalu koro")):
        return "open chrome"
    if any(token in text for token in ("vs code", "vscode", "ভিএস কোড")) and any(
        token in text for token in ("খোলো", "চালু করো", "kholo", "chalu koro")
    ):
        return "open vs code"
    if "folder" in text and any(token in text for token in ("তৈরি করো", "বানাও", "koro", "banao")):
        name = re.sub(r".*?folder\s*", "", text).strip()
        return f"create folder {name}" if name else text
    for prefix in ("ফোল্ডার তৈরি করো ", "একটি ফোল্ডার তৈরি করো ", "ফোল্ডার বানাও "):
        if text.startswith(prefix):
            return f"create folder {text.removeprefix(prefix).strip()}"
    for prefix in ("ফাইল খোলো ", "ফাইল খুলুন "):
        if text.startswith(prefix):
            return f"open file {text.removeprefix(prefix).strip()}"
    for prefix in ("ফাইল খুঁজে দাও ", "ফাইল খুঁজুন ", "ফাইল সার্চ করো "):
        if text.startswith(prefix):
            return f"find file {text.removeprefix(prefix).strip()}"
    for prefix in ("নোটপ্যাডে লিখ ", "নোটপ্যাডে টাইপ করো "):
        if text.startswith(prefix):
            return f"type {text.removeprefix(prefix).strip()} in notepad"
    return text


def _is_bengali_request(text: str) -> bool:
    if any("\u0980" <= character <= "\u09ff" for character in text):
        return True
    return bool(re.search(r"\b(?:kholo|kholun|koro|korun|koto|nao|banao)\b", text.lower()))


def _translate_response_to_bengali(response: str) -> str:
    if any("\u0980" <= character <= "\u09ff" for character in response):
        return response
    opening = re.match(r"Opening (.+), AK\.", response)
    if opening:
        return f"{opening.group(1)} চালু করছি।"
    created = re.match(r"Created folder (.+), AK\.", response)
    if created:
        return f"ফোল্ডার তৈরি করেছি: {created.group(1)}"
    screenshot = re.match(r"Screenshot saved to (.+), AK\.", response)
    if screenshot:
        return f"স্ক্রিনশট সংরক্ষণ করেছি: {screenshot.group(1)}"
    status = re.match(
        r"AK, CPU is ([\d.]+) percent, RAM is ([\d.]+) percent, disk is ([\d.]+) percent, and battery is (.+)\.",
        response,
    )
    if status:
        return (
            f"CPU ব্যবহার {status.group(1)} শতাংশ, RAM ব্যবহার {status.group(2)} শতাংশ, "
            f"ডিস্ক ব্যবহার {status.group(3)} শতাংশ, ব্যাটারি {status.group(4)}।"
        )
    if "could not find" in response.lower():
        return "দুঃখিত, অনুরোধ করা ফাইল বা অ্যাপটি খুঁজে পাইনি।"
    if "Desktop control is disabled" in response:
        return "PC নিয়ন্ত্রণ বন্ধ আছে। Settings থেকে অনুমতি দিলে এই কাজটি করতে পারব।"
    if response == "Opened Notepad and typed the requested text, AK.":
        return "Notepad খুলে আপনার লেখা টাইপ করেছি।"
    if response == "Screenshot cancelled, AK.":
        return "স্ক্রিনশট নেওয়া বাতিল করেছি।"
    if response == "Online and ready, AK.":
        return "আমি প্রস্তুত আছি।"
    return response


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
