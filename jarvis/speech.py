
from __future__ import annotations

import asyncio
import os
import re
import tempfile
from pathlib import Path
from difflib import SequenceMatcher, get_close_matches

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    import pygame
except ImportError:
    pygame = None

try:
    import speech_recognition as sr
except ImportError:
    sr = None

from jarvis.config import JarvisConfig
from jarvis.utils import clean_recognized_text, normalize

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None


class SpeechEngine:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config
        self.recognizer = sr.Recognizer() if sr is not None else None
        self.microphone = None
        self.tts_engine = None

        if self.recognizer is not None:
            self.recognizer.pause_threshold = self.config.speech.get("pause_threshold", 0.65)
            self.recognizer.phrase_threshold = self.config.speech.get("phrase_threshold", 0.25)
            self.recognizer.non_speaking_duration = self.config.speech.get("non_speaking_duration", 0.35)
            self.recognizer.dynamic_energy_threshold = True

        self.miss_count = 0
        self._microphone_initialized = False
        self._voice_output_initialized = False

        self.corrections = {
            "jervis": "jarvis",
            "service": "jarvis",
            "charvis": "jarvis",
            "jar vez": "jarvis",
            "jarvez": "jarvis",
            "javis": "jarvis",
            "google chrome": "chrome",
            "crome": "chrome",
            "chrome browser": "chrome",
            "visual studio": "visual studio code",
            "vs court": "vs code",
            "vs cold": "vs code",
            "power shell": "powershell",
            "taskmanager": "task manager",
            "you tube": "youtube",
            "whats app": "whatsapp",
            "opened": "open",
            "opin": "open",
            "opener": "open",
            "clothes": "close",
            "cloth": "close",
            "searching": "search",
            "searched": "search",
            "gugal": "google",
            "goggle": "google",
            "you too": "youtube",
            "note pad": "notepad",
            "tax manager": "task manager",
            "taxmanager": "task manager",
            "explora": "explorer",
            "files explorer": "file explorer",
            "setting": "settings",
            "calci": "calculator",
            "calculate": "calculator",
        }

        self.command_words = {
            "open",
            "close",
            "search",
            "find",
            "type",
            "press",
            "click",
            "move",
            "create",
            "delete",
            "remove",
            "rename",
            "copy",
            "volume",
            "mute",
            "pause",
            "play",
            "next",
            "previous",
            "time",
            "date",
            "note",
            "learn",
            "forget",
            "list",
            "explain",
            "write",
            "solve",
            "prepare",
            "shutdown",
            "restart",
            "sleep",
            "lock",
        }

    def initialize_microphone(self) -> bool:
        if self._microphone_initialized:
            return self.microphone is not None
        self._microphone_initialized = True
        try:
            if sr is None:
                raise OSError("speech_recognition is not installed")
            device_index = self.config.speech.get("microphone_index")
            self.microphone = sr.Microphone(device_index=device_index)
            with self.microphone as source:
                seconds = self.config.speech.get("ambient_noise_seconds", 0.6)
                self.recognizer.adjust_for_ambient_noise(source, duration=seconds)
            return True
        except (OSError, AttributeError) as exc:
            print(f"Microphone unavailable: {exc}")
            self.microphone = None
            return False

    def initialize_voice_output(self) -> bool:
        if self._voice_output_initialized:
            return self.tts_engine is not None or pygame is not None
        self._voice_output_initialized = True
        if self.config.speech.get("tts_engine", "pyttsx3") == "pyttsx3" and pyttsx3 is not None:
            try:
                self.tts_engine = pyttsx3.init()
                self.tts_engine.setProperty("rate", self.config.speech.get("pyttsx3_rate", 185))
                self.tts_engine.setProperty("volume", self.config.speech.get("pyttsx3_volume", 1.0))
                voice_id = self.config.speech.get("voice_id")
                if voice_id:
                    self.tts_engine.setProperty("voice", voice_id)
            except Exception as exc:
                print(f"Offline voice initialization failed: {exc}")
                self.tts_engine = None
        try:
            if pygame is not None:
                pygame.mixer.init()
        except Exception as exc:
            print(f"Audio playback unavailable: {exc}")
        return self.tts_engine is not None or pygame is not None

    def listen_once(
        self,
        timeout: int | None = None,
        phrase_time_limit: int | None = None
    ) -> str | None:

        if not self.initialize_microphone():
            return None
        if self.microphone is None or self.recognizer is None or sr is None:
            return None

        timeout = timeout or self.config.speech.get("listen_timeout", 6)

        phrase_time_limit = phrase_time_limit or self.config.speech.get(
            "phrase_time_limit", 12
        )

        try:
            with self.microphone as source:
                audio = self.recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit
                )

            heard = self._recognize_audio(audio)

            return self.clean_command(heard) if heard else None

        except sr.WaitTimeoutError:
            return None

        except sr.UnknownValueError:
            return None

    def listen_for_wake_phrase(self) -> str | None:

        heard = self.listen_once(
            timeout=self.config.speech.get("wake_timeout", 3),
            phrase_time_limit=self.config.speech.get(
                "wake_phrase_time_limit", 4
            ),
        )

        if heard and self.has_wake_word(heard):
            return heard

        return None

    def has_wake_word(self, text: str) -> bool:

        text = normalize(text)

        aliases = self.config.speech.get(
            "wake_aliases",
            [self.config.wake_word]
        )

        words = text.split()

        for alias in aliases:
            alias = normalize(alias)

            if alias in text:
                return True

            if any(
                SequenceMatcher(None, alias, word).ratio() >= 0.78
                for word in words
            ):
                return True

        return False

    def remove_wake_word(self, text: str | None) -> str:

        if not text:
            return ""

        text = clean_recognized_text(text, self.corrections)

        aliases = sorted(
            self.config.speech.get(
                "wake_aliases",
                [self.config.wake_word]
            ),
            key=len,
            reverse=True
        )

        for alias in aliases:
            alias = normalize(alias)
            text = re_sub_word(alias, "", text)

        return normalize(text.strip(" ,."))

    def listen_or_type(self) -> str | None:

        command = self.listen_once()

        if command:
            self.miss_count = 0
            return command

        self.miss_count += 1

        if (
            self.config.speech.get("text_fallback", True)
            and self.miss_count >= self.config.speech.get(
                "text_fallback_after_misses", 4
            )
        ):
            typed = input(
                "JARVIS did not hear clearly. "
                "Type command or press Enter to continue listening: "
            ).strip()

            self.miss_count = 0

            return self.clean_command(typed) if typed else None

        return None

    def clean_command(self, text: str) -> str:

        cleaned = clean_recognized_text(text, self.corrections)

        cleaned = re.sub(r"\bplease\b", "", cleaned)
        cleaned = re.sub(r"\bcan you\b", "", cleaned)
        cleaned = re.sub(r"\bcould you\b", "", cleaned)
        cleaned = re.sub(r"\bfor me\b", "", cleaned)

        cleaned = normalize(cleaned)

        words = cleaned.split()

        if words:
            first = words[0]

            if first not in self.command_words:
                match = get_close_matches(
                    first,
                    self.command_words,
                    n=1,
                    cutoff=0.78
                )

                if match:
                    words[0] = match[0]

        cleaned = " ".join(words)

        return normalize(cleaned)

    def speak(self, text: str) -> None:

        print(f"JARVIS: {text}")
        self.initialize_voice_output()

        # Offline voice output
        if self.tts_engine is not None:
            try:
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
                return

            except RuntimeError:
                self.tts_engine = None

        # Online Edge TTS fallback
        try:
            asyncio.run(self._speak_async(text))

        except Exception as exc:
            print(f"Voice output failed: {exc}")

    def _recognize_audio(self, audio: sr.AudioData) -> str | None:

        languages = [
            self.config.speech.get("recognition_language", "en-IN"),
            self.config.speech.get("recognition_fallback_language", "en-US"),
            *self.config.speech.get("recognition_extra_languages", []),
        ]

        for language in dict.fromkeys(languages):
            try:
                return normalize(
                    self.recognizer.recognize_google(
                        audio,
                        language=language
                    )
                )

            except sr.UnknownValueError:
                continue

            except sr.RequestError:
                return None

        return None

    async def _speak_async(self, text: str) -> None:

        if edge_tts is None or pygame is None:
            print(
                "Voice output unavailable: install edge-tts and pygame, "
                "or use pyttsx3."
            )
            return

        speech = self.config.speech

        voice = speech.get("voice", "en-GB-RyanNeural")

        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=speech.get("rate", "+0%"),
            volume=speech.get("volume", "+0%"),
        )

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=".mp3"
        ) as file:
            temp_path = Path(file.name)

        try:
            await communicate.save(str(temp_path))

            pygame.mixer.music.load(str(temp_path))
            pygame.mixer.music.play()

            while pygame.mixer.music.get_busy():
                await asyncio.sleep(0.1)

            pygame.mixer.music.unload()

        finally:
            try:
                os.remove(temp_path)

            except OSError:
                pass


def re_sub_word(
    pattern: str,
    replacement: str,
    text: str
) -> str:

    return __import__("re").sub(
        rf"\b{__import__('re').escape(pattern)}\b",
        replacement,
        text
    ).strip()
