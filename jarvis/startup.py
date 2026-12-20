from __future__ import annotations

import os
import subprocess
import sys

import winreg


STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE = "JARVIS"


def startup_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY) as key:
            winreg.QueryValueEx(key, STARTUP_VALUE)
            return True
    except FileNotFoundError:
        return False


def set_startup_enabled(enabled: bool) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY) as key:
        if enabled:
            if getattr(sys, "frozen", False):
                command = subprocess.list2cmdline([sys.executable, "--desktop", "--background"])
            else:
                executable = sys.executable
                if executable.lower().endswith("python.exe"):
                    pythonw = executable[:-10] + "pythonw.exe"
                    if os.path.exists(pythonw):
                        executable = pythonw
                script = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))
                command = subprocess.list2cmdline([executable, script, "--desktop", "--background"])
            winreg.SetValueEx(key, STARTUP_VALUE, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, STARTUP_VALUE)
            except FileNotFoundError:
                pass
