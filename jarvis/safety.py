from __future__ import annotations

from collections.abc import Callable

from jarvis.config import JarvisConfig
from jarvis.utils import normalize


class SafetyManager:
    def __init__(
        self,
        config: JarvisConfig,
        listen_for_confirmation: Callable[[str], str | None],
        speak: Callable[[str], None],
    ) -> None:
        self.config = config
        self.listen_for_confirmation = listen_for_confirmation
        self.speak = speak

    def is_dangerous(self, command: str) -> bool:
        text = normalize(command)
        return any(keyword in text for keyword in self.config.safety.get("dangerous_keywords", []))

    def confirm(self, action: str) -> bool:
        if not self.config.safety.get("require_confirmation", True):
            return True

        self.speak(f"AK, {action}. This action may affect your system. Do you want me to continue?")
        heard = self.listen_for_confirmation(action) or ""
        heard = normalize(heard)
        confirmations = self.config.safety.get("confirmation_words", [])
        if any(word in heard for word in confirmations):
            self.speak("Confirmed, AK.")
            return True

        self.speak("Action cancelled, AK.")
        return False
