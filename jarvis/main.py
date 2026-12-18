from __future__ import annotations

import argparse

from jarvis.assistant import JarvisAssistant
from jarvis.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser(description="JARVIS desktop assistant")
    parser.add_argument("--text", action="store_true", help="Run without microphone using typed commands")
    parser.add_argument("--once", help="Run one typed command and exit")
    parser.add_argument("--ui", action="store_true", help="Open the JARVIS web dashboard")
    args = parser.parse_args()

    config = load_config()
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
