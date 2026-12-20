from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime

from jarvis.config import JarvisConfig
from jarvis.credentials import get_api_key
from jarvis.memory import SessionMemory
from jarvis.utils import ensure_parent, normalize


class AIAssistant:
    """Offline brain with optional local LLM support.

    A JSON knowledge base handles fast known answers. If Ollama is installed
    and running, JARVIS can answer broader natural-language questions locally.
    """

    def __init__(self, config: JarvisConfig, memory: SessionMemory) -> None:
        self.config = config
        self.memory = memory
        self.brain_file = self.config.path("brain_file")
        self.knowledge = self._load_knowledge()

    def answer(self, prompt: str) -> str:
        text = normalize(prompt)
        knowledge_answer = self._knowledge_answer(text)
        if knowledge_answer:
            return knowledge_answer

        if any(phrase in text for phrase in ("your name", "who are you", "what are you")):
            return _localized(
                text,
                "I am JARVIS, your desktop assistant, AK.",
                "আমি JARVIS, আপনার ডেস্কটপ সহকারী।",
            )

        if "my name" in text:
            return f"Your name is {self.config.user_name}, sir."

        if "time" in text:
            return f"AK, the time is {datetime.now().strftime('%I:%M %p')}."

        if "date" in text or "day" in text:
            return f"AK, today is {datetime.now().strftime('%A, %d %B %Y')}."

        if "what can you do" in text or "help" == text:
            return (
                "AK, I can open apps, search the web, manage files, type text, "
                "press shortcuts, control media, check system status, save notes, "
                "manage todos, and ask before risky actions."
            )

        if "python" in text:
            return _localized(
                text,
                "Python is a programming language used for automation, apps, AI, data work, and scripts.",
                "Python একটি প্রোগ্রামিং ভাষা, যা অটোমেশন, অ্যাপ, AI, ডেটা বিশ্লেষণ এবং স্ক্রিপ্ট তৈরিতে ব্যবহৃত হয়।",
            )

        if "jarvis" in text and ("status" in text or "online" in text):
            return "All local systems are operational, AK."

        if "last command" in text and self.memory.command_history:
            return f"AK, your last command was: {self.memory.command_history[-1]}"

        if self.config.ai.get("use_local_llm", True):
            llm_answer = self._local_llm_answer(prompt)
            if llm_answer:
                return self._limit_words(llm_answer)
            return _localized(
                text,
                "AK, I could not reach the configured AI model. Check that the selected provider is running, the model is available, and its connection settings are correct.",
                "দুঃখিত, কনফিগার করা AI মডেলের সঙ্গে সংযোগ করা যায়নি। নির্বাচিত প্রোভাইডার চালু আছে এবং মডেলটি পাওয়া যাচ্ছে কি না দেখুন।",
            )

        return _localized(
            text,
            "AK, I did not recognize that as a command. Try a shorter request or enable a language model for broader answers.",
            "দুঃখিত, অনুরোধটি বুঝতে পারিনি। সংক্ষিপ্ত করে বলুন অথবা বিস্তৃত উত্তরের জন্য একটি ভাষা মডেল চালু করুন।",
        )

    def learn(self, topic: str, answer: str) -> str:
        topic = normalize(topic)
        answer = answer.strip()
        if not topic or not answer:
            return "AK, say learn topic means answer."
        self.knowledge[topic] = answer
        self._save_knowledge()
        return f"I have learned about {topic}, AK."

    def forget(self, topic: str) -> str:
        topic = normalize(topic)
        if topic not in self.knowledge:
            return f"AK, I do not have stored knowledge for {topic}."
        del self.knowledge[topic]
        self._save_knowledge()
        return f"I have forgotten {topic}, AK."

    def list_topics(self) -> str:
        if not self.knowledge:
            return "AK, my local brain has no learned topics yet."
        topics = ", ".join(sorted(self.knowledge.keys())[:20])
        return f"AK, I know these topics: {topics}."

    def brain_status(self) -> str:
        if not self.config.ai.get("use_local_llm", True):
            return f"AK, local LLM mode is off. I have {len(self.knowledge)} stored knowledge topics."
        provider = os.getenv("JARVIS_AI_PROVIDER", self.config.ai.get("local_provider", "ollama"))
        if provider == "openai-compatible":
            if (os.getenv("JARVIS_API_KEY") or get_api_key()) and (
                os.getenv("JARVIS_API_URL") or self.config.ai.get("openai_compatible_url")
            ):
                model = os.getenv("JARVIS_MODEL", self.config.ai.get("local_model", "configured model"))
                return f"AK, my configured AI provider is set for {model}, with {len(self.knowledge)} stored topics."
            return f"AK, cloud-provider mode needs an API key in Windows Credential Manager and an endpoint URL. I have {len(self.knowledge)} stored topics."
        if self._ollama_available():
            model = self.config.ai.get("local_model", "llama3.2:3b")
            return f"AK, my local language brain is online using {model}, with {len(self.knowledge)} stored topics."
        return (
            "AK, my stored knowledge brain is online, but the advanced local language model is offline. "
            "Start Ollama and pull the configured model."
        )

    def _knowledge_answer(self, text: str) -> str | None:
        cleaned = (
            text.removeprefix("what is ")
            .removeprefix("who is ")
            .removeprefix("explain ")
            .removeprefix("tell me about ")
            .strip()
        )
        if cleaned in self.knowledge:
            return self.knowledge[cleaned]
        for topic, answer in self.knowledge.items():
            if topic in cleaned or cleaned in topic:
                return answer
        return None

    def _load_knowledge(self) -> dict[str, str]:
        ensure_parent(self.brain_file)
        if not self.brain_file.exists():
            self.brain_file.write_text("{}", encoding="utf-8")
            return {}
        try:
            data = json.loads(self.brain_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
        return {normalize(str(key)): str(value) for key, value in data.items()}

    def _save_knowledge(self) -> None:
        ensure_parent(self.brain_file)
        self.brain_file.write_text(json.dumps(self.knowledge, indent=2), encoding="utf-8")

    def _local_llm_answer(self, prompt: str) -> str | None:
        if not self.config.ai.get("use_local_llm", True):
            return None
        provider = os.getenv("JARVIS_AI_PROVIDER", self.config.ai.get("local_provider", "ollama"))
        if provider == "openai-compatible":
            return self._openai_compatible_answer(prompt)
        if provider != "ollama":
            return None

        history = self._conversation_history(prompt)
        payload = {
            "model": self.config.ai.get("local_model", "llama3.2:3b"),
            "stream": False,
            "options": self.config.ai.get("ollama_options", {}),
            "messages": [
                {"role": "system", "content": self.config.ai.get("system_prompt", "")},
                *history[-4:],
                {"role": "user", "content": prompt},
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.config.ai.get("local_url", "http://localhost:11434/api/chat"),
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(
                request,
                timeout=int(self.config.ai.get("timeout_seconds", 90)),
            ) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return None
        message = body.get("message", {})
        content = str(message.get("content", "")).strip()
        return content or None

    def _openai_compatible_answer(self, prompt: str) -> str | None:
        api_key = os.getenv("JARVIS_API_KEY") or get_api_key() or ""
        url = os.getenv("JARVIS_API_URL", self.config.ai.get("openai_compatible_url", ""))
        if not api_key or not url:
            return None
        history = self._conversation_history(prompt)
        payload = {
            "model": os.getenv("JARVIS_MODEL", self.config.ai.get("local_model", "")),
            "messages": [
                {"role": "system", "content": self.config.ai.get("system_prompt", "")},
                *history[-4:],
                {"role": "user", "content": prompt},
            ],
        }
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(
                request,
                timeout=int(self.config.ai.get("timeout_seconds", 90)),
            ) as response:
                body = json.loads(response.read().decode("utf-8"))
        except (OSError, urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return None
        choices = body.get("choices", [])
        if not choices:
            return None
        content = choices[0].get("message", {}).get("content", "")
        return str(content).strip() or None

    def _conversation_history(self, prompt: str) -> list[dict[str, str]]:
        history = self.memory.transcript()
        if history and history[-1].get("role") == "user" and history[-1].get("content") == prompt:
            return history[:-1]
        return history

    def _limit_words(self, answer: str) -> str:
        max_words = int(self.config.ai.get("max_answer_words", 90))
        words = answer.split()
        if len(words) <= max_words:
            return answer
        return " ".join(words[:max_words]) + "..."

    def _ollama_available(self) -> bool:
        request = urllib.request.Request("http://localhost:11434/api/tags", method="GET")
        try:
            with urllib.request.urlopen(request, timeout=3):
                return True
        except OSError:
            return False


def _localized(text: str, english: str, bengali: str) -> str:
    if any("\u0980" <= character <= "\u09ff" for character in text):
        return bengali
    return english
