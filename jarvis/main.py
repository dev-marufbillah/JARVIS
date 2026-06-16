from __future__ import annotations

import argparse

from jarvis.assistant import JarvisAssistant
from jarvis.config import load_config


def main() -> None:
    parser = argparse.ArgumentParser(description="JARVIS desktop assistant")
    parser.add_argument("--text", action="store_true", help="Run without microphone using typed commands")
    parser.add_argument("--once", help="Run one typed command and exit")
    args = parser.parse_args()

    config = load_config()
    assistant = JarvisAssistant(config)
    if args.once:
        print(assistant.handle_text(args.once))
    elif args.text:
        assistant.run_text_mode()
    else:
        assistant.run()
