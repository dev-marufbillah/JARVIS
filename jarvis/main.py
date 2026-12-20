from __future__ import annotations

import argparse

from jarvis.assistant import JarvisAssistant
from jarvis.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser(description="JARVIS desktop assistant")
    parser.add_argument("--text", action="store_true", help="Run without microphone using typed commands")
    parser.add_argument("--once", help="Run one typed command and exit")
    parser.add_argument("--ui", action="store_true", help="Open the JARVIS web dashboard")
    parser.add_argument("--desktop", action="store_true", help="Open the native JARVIS desktop app")
    parser.add_argument("--background", action="store_true", help="Start hidden in the system tray")
    parser.add_argument("--self-check", action="store_true", help="Check packaged dependencies and configuration")
    args = parser.parse_args()

    try:
        config = load_config()
    except (OSError, ValueError) as exc:
        if args.desktop:
            import tkinter as tk
            from tkinter import messagebox

            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("JARVIS configuration error", str(exc))
            root.destroy()
            return
        raise
    if args.self_check:
        import json
        from jarvis.diagnostics import write_diagnostics

        result, path = write_diagnostics(config)
        print(json.dumps(result, indent=2))
        print(f"Diagnostics written to {path}")
        if not result["ok"]:
            raise SystemExit(1)
        return
    if args.desktop:
        from jarvis.desktop_app import run_desktop
        run_desktop(config, start_hidden=args.background)
        return
    if args.ui:
        from jarvis.web_app import run_ui
        run_ui(config)
        return
    assistant = JarvisAssistant(config)
    if args.once:
        print(assistant.handle_text(args.once))
    elif args.text:
        assistant.run_text_mode()
    else:
        assistant.run()
