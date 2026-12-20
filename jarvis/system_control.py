from __future__ import annotations

import os
import datetime
import difflib
import shutil
import subprocess
import time
import webbrowser
import winreg
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

import psutil
import pyautogui

from jarvis.config import JarvisConfig
from jarvis.utils import friendly_path


class SystemController:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config
        self.app_index = self._build_app_index()

    def open_app(self, app_name: str) -> str:
        app_key = app_name.strip().lower()
        command = self._resolve_app_command(app_key)
        if command is None:
            suggestion = self._suggest_app(app_key)
            if suggestion:
                return f"AK, I could not find {app_name}. Did you mean {suggestion}?"
            return f"AK, I could not find an installed application named {app_name}."
        try:
            command_path = Path(str(command).strip('"'))
            if str(command).endswith(":"):
                os.startfile(str(command))
            elif str(command).lower().endswith(".lnk") or command_path.exists():
                os.startfile(str(command_path if command_path.exists() else command))
            else:
                subprocess.Popen(command, shell=True)
            return f"Opening {app_name}, AK."
        except OSError as exc:
            return f"AK, I could not open {app_name}: {exc}"

    def take_screenshot(self, output_dir: Path | None = None) -> str:
        destination_dir = output_dir or (Path.home() / "Pictures" / "JARVIS Screenshots")
        try:
            destination_dir.mkdir(parents=True, exist_ok=True)
            path = destination_dir / f"JARVIS-{datetime.datetime.now():%Y%m%d-%H%M%S}.png"
            pyautogui.screenshot().save(path)
        except (OSError, RuntimeError) as exc:
            return f"AK, I could not capture a screenshot: {exc}"
        return f"Screenshot saved to {path}, AK."

    def list_apps(self, limit: int = 25) -> str:
        names = sorted(self.app_index.keys())
        if not names:
            return "AK, I could not detect any applications yet."
        shown = ", ".join(names[:limit])
        return f"AK, I detected {len(names)} applications. First entries are: {shown}."

    def find_apps(self, query: str, limit: int = 8) -> str:
        query = query.strip().lower()
        matches = [name for name in sorted(self.app_index.keys()) if query in name]
        if not matches:
            matches = difflib.get_close_matches(query, self.app_index.keys(), n=limit, cutoff=0.35)
        if not matches:
            return f"AK, I could not find apps matching {query}."
        return "AK, matching apps are: " + ", ".join(matches[:limit]) + "."

    def close_app(self, app_name: str) -> str:
        target = app_name.strip().lower()
        targets = {target, target.replace(" ", "")}
        resolved = self._resolve_app_command(target)
        if resolved:
            command_stem = Path(str(resolved).strip('"')).stem.lower()
            if command_stem:
                targets.add(command_stem)
        closed = 0
        for process in psutil.process_iter(["name"]):
            name = (process.info.get("name") or "").lower()
            if any(candidate in name for candidate in targets):
                process.terminate()
                closed += 1
        if closed:
            return f"Closed {closed} matching process for {app_name}, AK."
        return f"AK, I could not find an open app matching {app_name}."

    def switch_apps(self) -> str:
        pyautogui.hotkey("alt", "tab")
        return "Switching applications, AK."

    def minimize_window(self) -> str:
        pyautogui.hotkey("win", "down")
        return "Minimizing the current window, AK."

    def maximize_window(self) -> str:
        pyautogui.hotkey("win", "up")
        return "Maximizing the current window, AK."

    def open_website(self, target: str) -> str:
        url = target.strip()
        if "." in url and not url.startswith(("http://", "https://")):
            url = "https://" + url
        webbrowser.open(url)
        return f"Opening {target}, AK."

    def google_search(self, query: str) -> str:
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(query)}")
        return f"Searching Google for {query}, AK."

    def youtube_search(self, query: str) -> str:
        webbrowser.open(f"https://www.youtube.com/results?search_query={quote_plus(query)}")
        return f"Searching YouTube for {query}, AK."

    def read_page_title(self, target: str) -> str:
        url = target.strip()
        if not url:
            return "AK, please give me a web address."
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        request = Request(url, headers={"User-Agent": "JARVIS/0.1"})
        try:
            with urlopen(request, timeout=8) as response:
                html = response.read(200_000).decode("utf-8", errors="ignore")
        except OSError as exc:
            return f"AK, I could not read that page title: {exc}"
        parser = _TitleParser()
        parser.feed(html)
        return f"AK, the page title is {parser.title}." if parser.title else "AK, I could not find a page title."

    def media_key(self, key: str) -> str:
        pyautogui.press(key)
        return "Media command sent, AK."

    def volume(self, direction: str) -> str:
        key = "volumeup" if direction == "up" else "volumedown"
        pyautogui.press(key, presses=3)
        return f"Volume {direction}, AK."

    def mute(self) -> str:
        pyautogui.press("volumemute")
        return "Audio muted, AK."

    def type_text(self, text: str) -> str:
        pyautogui.write(text, interval=0.01)
        return "Typed it, AK."

    def type_in_notepad(self, text: str) -> str:
        opened = self.open_app("notepad")
        if not opened.startswith("Opening "):
            return f"AK, I could not type in Notepad. {opened}"
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            active_window = pyautogui.getActiveWindow()
            if active_window and "notepad" in str(getattr(active_window, "title", "")).lower():
                break
            time.sleep(0.2)
        else:
            return "Notepad was opened, but it did not become the active window; I did not type anything."
        try:
            pyautogui.write(text, interval=0.01)
        except (OSError, RuntimeError, ValueError, pyautogui.PyAutoGUIException) as exc:
            return f"AK, Notepad opened, but I could not type the text: {exc}"
        return "Opened Notepad and typed the requested text, AK."

    def press_shortcut(self, shortcut: str) -> str:
        keys = [key.strip().lower() for key in shortcut.replace("+", " ").split() if key.strip()]
        if not keys:
            return "AK, I need a shortcut to press."
        pyautogui.hotkey(*keys)
        return f"Pressed {shortcut}, AK."

    def click(self) -> str:
        pyautogui.click()
        return "Clicked, AK."

    def move_mouse(self, x: int, y: int) -> str:
        pyautogui.moveTo(x, y, duration=0.2)
        return f"Moved the mouse to {x}, {y}, AK."

    def system_status(self) -> str:
        cpu = psutil.cpu_percent(interval=0.5)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage(Path.home().anchor).percent
        battery = psutil.sensors_battery()
        battery_text = f"{battery.percent:.0f} percent" if battery else "not available"
        return f"AK, CPU is {cpu:.0f} percent, RAM is {ram:.0f} percent, disk is {disk:.0f} percent, and battery is {battery_text}."

    def network_status(self) -> str:
        stats = psutil.net_if_stats()
        active = [name for name, stat in stats.items() if stat.isup]
        if not active:
            return "AK, I do not see an active network adapter."
        return "AK, active network adapters are " + ", ".join(active[:5]) + "."

    def open_file_or_folder(self, query: str) -> str:
        match = self.find_file(query)
        if match is None:
            return f"AK, I could not find {query}."
        try:
            os.startfile(str(match))
        except OSError as exc:
            return f"AK, I could not open {match}: {exc}"
        return f"Opening {match.name}, AK."

    def find_file(self, query: str) -> Path | None:
        query = os.path.expandvars(query.strip().strip('"'))
        if not query:
            return None
        direct_path = Path(query).expanduser()
        if direct_path.is_absolute() or direct_path.exists():
            try:
                resolved = direct_path.resolve()
                return resolved if resolved.exists() else None
            except OSError:
                return None
        query = query.lower()
        search_roots = [
            self.config.path("desktop"),
            self.config.path("documents"),
            self.config.path("downloads"),
        ]
        for root in search_roots:
            if not root.exists():
                continue
            try:
                for path in root.rglob("*"):
                    if query in path.name.lower():
                        return path
            except OSError:
                continue
        return None

    def create_folder(self, name: str, base_key: str = "documents") -> str:
        folder_name = name.strip().strip('"')
        if not folder_name or Path(folder_name).name != folder_name or folder_name in {".", ".."}:
            return "AK, use a folder name without a path."
        root = self.config.path(base_key).resolve()
        folder = root / folder_name
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return f"AK, I could not create that folder: {exc}"
        return f"Created folder {folder}, AK."

    def rename_path(self, old_query: str, new_name: str) -> str:
        path = self.find_file(old_query)
        if path is None:
            return f"AK, I could not find {old_query}."
        new_name = new_name.strip().strip('"')
        if not new_name or Path(new_name).name != new_name or new_name in {".", ".."}:
            return "AK, use a new file name without a path."
        new_path = path.with_name(new_name)
        try:
            path.rename(new_path)
        except OSError as exc:
            return f"AK, I could not rename {path.name}: {exc}"
        return f"Renamed it to {new_path.name}, AK."

    def copy_path(self, query: str, destination_key: str) -> str:
        source = self.find_file(query)
        if source is None:
            return f"AK, I could not find {query}."
        destination_root = self.config.path(destination_key)
        destination = destination_root / source.name
        try:
            destination_root.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, destination, dirs_exist_ok=True)
            else:
                shutil.copy2(source, destination)
        except OSError as exc:
            return f"AK, I could not copy {source.name}: {exc}"
        return f"Copied {source.name} to {friendly_path(destination_root)}, AK."

    def move_path(self, query: str, destination_key: str) -> str:
        source = self.find_file(query)
        if source is None:
            return f"AK, I could not find {query}."
        destination_root = self.config.path(destination_key)
        try:
            destination_root.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(destination_root / source.name))
        except OSError as exc:
            return f"AK, I could not move {source.name}: {exc}"
        return f"Moved {source.name} to {friendly_path(destination_root)}, AK."

    def delete_path(self, query: str) -> str:
        path = self.find_file(query)
        if path is None:
            return f"AK, I could not find {query}."
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        except OSError as exc:
            return f"AK, I could not delete {path.name}: {exc}"
        return f"Deleted {path.name}, AK."

    def organize_downloads(self) -> str:
        downloads = self.config.path("downloads")
        categories = {
            "Images": {".jpg", ".jpeg", ".png", ".gif", ".webp"},
            "Documents": {".pdf", ".doc", ".docx", ".txt", ".xlsx", ".pptx"},
            "Archives": {".zip", ".rar", ".7z"},
            "Installers": {".exe", ".msi"},
            "Videos": {".mp4", ".mov", ".mkv"},
        }
        moved = 0
        for item in downloads.iterdir() if downloads.exists() else []:
            if item.is_dir():
                continue
            for folder, suffixes in categories.items():
                if item.suffix.lower() in suffixes:
                    target = downloads / folder
                    target.mkdir(exist_ok=True)
                    shutil.move(str(item), str(target / item.name))
                    moved += 1
                    break
        return f"Organized {moved} download files, AK."

    def run_command(self, command: str) -> str:
        allowed = {
            "git status": "git status",
            "git pull": "git pull",
            "git log": "git log --oneline -10",
            "systeminfo": "systeminfo",
            "ipconfig": "ipconfig",
        }
        normalized = command.strip().lower()
        executable = allowed.get(normalized)
        if executable is None:
            self._log_activity(f"Blocked unapproved command: {command}")
            return "AK, that command is not on my approved command allowlist."
        try:
            subprocess.Popen(executable, shell=True)
            self._log_activity(f"Approved command started: {executable}")
            return "Approved command started, AK."
        except OSError as exc:
            self._log_activity(f"Command failed: {exc}")
            return f"AK, the command could not be started: {exc}"

    def emergency_stop(self) -> str:
        pyautogui.FAILSAFE = True
        self._log_activity("Emergency stop requested")
        return "Emergency stop activated. Pending automation has been stopped, AK."

    def _log_activity(self, message: str) -> None:
        log_file = self.config.path("activity_log")
        log_file.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().isoformat(timespec="seconds")
        with log_file.open("a", encoding="utf-8") as file:
            file.write(f"[{stamp}] {message}\n")

    def open_terminal(self) -> str:
        return self.open_app("terminal")

    def lock_screen(self) -> str:
        subprocess.Popen("rundll32.exe user32.dll,LockWorkStation", shell=True)
        return "Locking the screen, AK."

    def sleep(self) -> str:
        subprocess.Popen("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
        return "Entering sleep mode, AK."

    def shutdown(self) -> str:
        subprocess.Popen("shutdown /s /t 30", shell=True)
        return "Shutting down in 30 seconds. Say cancel shutdown to abort, AK."

    def restart(self) -> str:
        subprocess.Popen("shutdown /r /t 30", shell=True)
        return "Restarting in 30 seconds. Say cancel restart to abort, AK."

    def cancel_shutdown(self) -> str:
        try:
            subprocess.run("shutdown /a", shell=True, check=True, capture_output=True)
        except subprocess.CalledProcessError:
            return "AK, there is no scheduled shutdown or restart to cancel."
        return "The scheduled shutdown or restart was cancelled, AK."

    def _resolve_app_command(self, app_key: str) -> str | None:
        aliases = {
            "chrome": ("google chrome", "chrome", "chrome.exe"),
            "google chrome": ("chrome", "chrome.exe"),
            "vs code": ("visual studio code", "vscode", "code"),
            "vscode": ("visual studio code", "vs code", "code"),
            "visual studio code": ("vs code", "vscode", "code"),
        }
        if app_key in self.config.apps:
            return self.config.apps[app_key]
        if app_key in self.app_index:
            return self.app_index[app_key]
        for alias in aliases.get(app_key, ()):
            if alias in self.app_index:
                return self.app_index[alias]
            executable = shutil.which(alias)
            if executable:
                return executable
        if app_key in {"chrome", "google chrome"}:
            for candidate in (
                Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
                Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Google/Chrome/Application/chrome.exe",
                Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
            ):
                if candidate.is_file():
                    return str(candidate)
        matches = difflib.get_close_matches(app_key, self.app_index.keys(), n=1, cutoff=0.72)
        if matches:
            return self.app_index[matches[0]]
        return shutil.which(app_key)

    def _suggest_app(self, app_key: str) -> str | None:
        matches = difflib.get_close_matches(app_key, self.app_index.keys(), n=1, cutoff=0.55)
        return matches[0] if matches else None

    def _build_app_index(self) -> dict[str, str]:
        index: dict[str, str] = {name.lower(): command for name, command in self.config.apps.items()}
        index.update(self._start_menu_shortcuts())
        index.update(self._path_executables())
        index.update(self._registry_app_paths())
        return index

    def _start_menu_shortcuts(self) -> dict[str, str]:
        roots: list[tuple[Path, bool]] = []
        for variable in ("APPDATA", "PROGRAMDATA"):
            value = os.environ.get(variable)
            if value:
                roots.append((Path(value) / "Microsoft/Windows/Start Menu/Programs", True))
        roots.extend((
            (Path.home() / "Desktop", False),
            (Path(os.environ.get("PUBLIC", "C:/Users/Public")) / "Desktop", False),
        ))
        shortcuts: dict[str, str] = {}
        for root, recursive in roots:
            if not root.exists():
                continue
            shortcut_paths = root.rglob("*.lnk") if recursive else root.glob("*.lnk")
            for shortcut in shortcut_paths:
                name = shortcut.stem.lower()
                shortcuts[name] = str(shortcut)
                shortcuts[name.replace("-", " ")] = str(shortcut)
        return shortcuts

    def _path_executables(self) -> dict[str, str]:
        executables: dict[str, str] = {}
        for folder in os.environ.get("PATH", "").split(os.pathsep):
            path = Path(folder)
            if not path.exists():
                continue
            for exe in path.glob("*.exe"):
                executables[exe.stem.lower()] = str(exe)
        return executables

    def _registry_app_paths(self) -> dict[str, str]:
        entries: dict[str, str] = {}
        registry_locations = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"),
        ]
        for hive, subkey in registry_locations:
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    for index in range(winreg.QueryInfoKey(key)[0]):
                        app_subkey = winreg.EnumKey(key, index)
                        try:
                            with winreg.OpenKey(key, app_subkey) as app_key:
                                command = winreg.QueryValue(app_key, None)
                                entries[Path(app_subkey).stem.lower()] = command
                        except OSError:
                            continue
            except OSError:
                continue
        return entries


class _TitleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.title = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "title":
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data.strip()
