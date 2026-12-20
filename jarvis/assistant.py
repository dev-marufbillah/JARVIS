from __future__ import annotations

from jarvis.ai import AIAssistant
from jarvis.commands import CommandRouter
from jarvis.config import JarvisConfig
from jarvis.memory import SessionMemory, StructuredMemory
from jarvis.productivity import ProductivityManager
from jarvis.safety import SafetyManager
from jarvis.speech import SpeechEngine
from jarvis.system_control import SystemController
from jarvis.utils import normalize


class JarvisAssistant:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config
        self.memory = SessionMemory(max_messages=config.ai.get("max_memory_messages", 12))
        self.structured_memory = StructuredMemory(config.path("memory_file"))
        self.speech = SpeechEngine(config)
        self.system = SystemController(config)
        self.productivity = ProductivityManager(config)
        self.ai = AIAssistant(config, self.memory)
        self.safety = SafetyManager(config, self._console_confirmation, self.speech.speak)
        self.router = CommandRouter(self.system, self.productivity, self.ai, self.safety)
        self.off_mode = False

    def run(self) -> None:
        consent = input(
            "JARVIS will continuously access the microphone for voice commands. "
            "Type yes to continue: "
        ).strip().lower()
        if consent not in {"yes", "y"}:
            print("Microphone listening is off. Use --text for a text-only session.")
            return
        self.safety.listen_for_confirmation = lambda _action: self.speech.listen_or_type()
        self.speech.speak(f"JARVIS online. Good day, {self.config.user_name}.")
        while True:
            if self.config.speech.get("always_listening", True):
                heard = self.speech.listen_or_type()
            else:
                heard = self.speech.listen_for_wake_phrase()
                if not heard and self.config.speech.get("command_mode_without_wake", False):
                    heard = self.speech.listen_or_type()
                if not heard:
                    continue

                heard = self.speech.remove_wake_word(heard)

            if not heard:
                continue

            command = self.speech.remove_wake_word(heard)
            if not command:
                if self.config.speech.get("speak_wake_ack", False):
                    self.speech.speak("Yes, AK?")
                command = self.speech.listen_or_type()

            if not command:
                if self.config.speech.get("speak_wake_ack", False):
                    self.speech.speak("I did not catch that, AK.")
                continue

            self._handle_command(command)

    def run_text_mode(self) -> None:
        print("JARVIS text mode. Type commands, or type exit to quit.")
        self.safety.listen_for_confirmation = self._console_confirmation
        while True:
            command = input("AK> ").strip()
            if not command:
                continue
            if command.lower() in {"exit", "quit"}:
                print("JARVIS: Going offline, AK.")
                return
            response = self.handle_text(command)
            print(f"JARVIS: {response}")

    def handle_text(self, command: str) -> str:
        return self._handle_command(command, speak=False)

    def _handle_command(self, command: str, speak: bool = True) -> str:
        text = normalize(command)
        if self.config.speech.get("show_heard_text", True):
            print(f"Heard: {text}")

        if self._is_wake_only(text):
            response = f"Yes, {self.config.user_name}. I am listening."
            if speak:
                self.speech.speak(response)
            return response

        if self._is_off_command(text):
            self.off_mode = True
            response = "Going to off mode. Call me anytime, AK."
            if speak:
                self.speech.speak(response)
            return response

        if self.off_mode:
            if self._is_wake_up_command(text):
                self.off_mode = False
                response = "I am back online, AK."
                if speak:
                    self.speech.speak(response)
                return response
            return "I am in off mode, AK."

        if text in {"emergency stop", "stop all actions", "stop jarvis"}:
            response = self.system.emergency_stop()
            self.off_mode = True
            if speak:
                self.speech.speak(response)
            return response

        self.memory.remember_command(text)
        response = self.router.handle(text)
        self.memory.add("assistant", response)
        if speak:
            self.speech.speak(response)
        return response

    def _is_wake_only(self, text: str) -> bool:
        wake_words = set(self.config.speech.get("wake_aliases", [self.config.wake_word]))
        wake_words.add(self.config.wake_word)
        return text in {normalize(word) for word in wake_words}

    def _is_off_command(self, text: str) -> bool:
        commands = self.config.raw.get("off_mode_commands", [self.config.off_mode_command])
        return text in {normalize(command) for command in commands}

    def _is_wake_up_command(self, text: str) -> bool:
        commands = self.config.raw.get("wake_up_commands", [self.config.wake_up_command])
        return text in {normalize(command) for command in commands}

    @staticmethod
    def _console_confirmation(action: str) -> str | None:
        return input(f"Confirm this action ({action})? Type yes to continue: ")
