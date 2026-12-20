
from __future__ import annotations

import asyncio
import os
import queue
import re
import tempfile
import json
import threading
import time
from pathlib import Path
from difflib import SequenceMatcher, get_close_matches
from typing import Callable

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
from jarvis.config import bundled_resource_path
from jarvis.utils import clean_recognized_text, normalize

try:
    import pyttsx3
except ImportError:
    pyttsx3 = None

try:
    import vosk
except ImportError:
    vosk = None


class SpeechEngine:
    def __init__(self, config: JarvisConfig) -> None:
        self.config = config
        self.recognizer = sr.Recognizer() if sr is not None else None
        self.microphone = None
        self.tts_engine = None
        self._capture_active = False
        self._status_callback: Callable[[str], None] | None = None
        self._microphone_error: str | None = None

        if self.recognizer is not None:
            self.recognizer.pause_threshold = self.config.speech.get("pause_threshold", 0.65)
            self.recognizer.phrase_threshold = self.config.speech.get("phrase_threshold", 0.25)
            self.recognizer.non_speaking_duration = self.config.speech.get("non_speaking_duration", 0.35)
            self.recognizer.dynamic_energy_threshold = True

        self.miss_count = 0
        self._microphone_initialized = False
        self._voice_output_initialized = False
        self._vosk_model = None
        self._speech_queue: queue.Queue[tuple[str, threading.Event, list[str]] | None] = queue.Queue()
        self._speech_worker_thread: threading.Thread | None = None
        self._speech_worker_lock = threading.Lock()
        self._speech_cancelled = threading.Event()
        self._last_voice_error: str | None = None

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

    def set_status_callback(self, callback: Callable[[str], None] | None) -> None:
        self._status_callback = callback

    def _notify_status(self, status: str) -> None:
        if self._status_callback is not None:
            self._status_callback(status)

    def initialize_microphone(self) -> bool:
        if self._microphone_initialized:
            return self.microphone is not None
        self._microphone_error = None
        try:
            if sr is None:
                raise OSError("speech_recognition is not installed")
            device_index = self.config.speech.get("microphone_index")
            self.microphone = sr.Microphone(device_index=device_index)
            with self.microphone as source:
                seconds = self.config.speech.get("ambient_noise_seconds", 0.6)
                self.recognizer.adjust_for_ambient_noise(source, duration=seconds)
            self._microphone_initialized = True
            return True
        except Exception as exc:
            self._microphone_error = f"{type(exc).__name__}: {exc}"
            print(f"Microphone unavailable: {self._microphone_error}")
            self.microphone = None
            self._notify_status("Unavailable")
            return False

    @property
    def microphone_status(self) -> str:
        if self._capture_active:
            return "Capturing"
        if self._microphone_initialized and self.microphone is not None:
            return "Ready"
        if self._microphone_error:
            return "Unavailable"
        return "Off"

    @property
    def last_voice_error(self) -> str | None:
        return self._last_voice_error

    def initialize_voice_output(self) -> bool:
        if self._voice_output_initialized:
            return self._voice_output_available()
        self._voice_output_initialized = True
        return self._voice_output_available()

    def _voice_output_available(self) -> bool:
        offline_available = pyttsx3 is not None
        online_available = (
            bool(self.config.speech.get("allow_online_tts", False))
            and edge_tts is not None
            and pygame is not None
        )
        return offline_available or online_available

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
                self._capture_active = True
                self._notify_status("Capturing")
                try:
                    audio = self.recognizer.listen(
                        source,
                        timeout=timeout,
                        phrase_time_limit=phrase_time_limit,
                    )
                finally:
                    self._capture_active = False
                    self._notify_status("Ready")

        except sr.WaitTimeoutError:
            return None

        except sr.UnknownValueError:
            return None
        except Exception as exc:
            self._capture_active = False
            self._microphone_initialized = False
            self._microphone_error = f"{type(exc).__name__}: {exc}"
            self.microphone = None
            self._notify_status("Unavailable")
            raise
        heard = self._recognize_audio(audio)
        return self.clean_command(heard) if heard else None

    def listen_for_wake_phrase(self) -> str | None:
        if not self.initialize_microphone() or self.microphone is None or sr is None:
            return None
        try:
            with self.microphone as source:
                self._capture_active = True
                self._notify_status("Capturing")
                try:
                    audio = self.recognizer.listen(
                        source,
                        timeout=self.config.speech.get("wake_timeout", 1),
                        phrase_time_limit=self.config.speech.get("wake_phrase_time_limit", 4),
                    )
                finally:
                    self._capture_active = False
                    self._notify_status("Ready")
        except sr.WaitTimeoutError:
            return None
        except Exception as exc:
            self._capture_active = False
            self._microphone_initialized = False
            self._microphone_error = f"{type(exc).__name__}: {exc}"
            self.microphone = None
            self._notify_status("Unavailable")
            raise
        phrase = normalize(self.config.speech.get("wake_phrase", "hey jarvis"))
        heard = self._recognize_vosk(audio, [phrase, "[unk]"])
        if heard and self.has_wake_word(heard):
            expanded = self._recognize_vosk(audio)
            return expanded if expanded and self.has_wake_word(expanded) else heard
        if not heard:
            return None
        expanded = self._recognize_vosk(audio)
        return expanded if expanded and self.has_wake_word(expanded) else None

    def has_wake_word(self, text: str) -> bool:

        text = normalize(text)
        wake_phrase = normalize(self.config.speech.get("wake_phrase", "hey jarvis"))
        if not wake_phrase:
            return False
        return wake_phrase in text or SequenceMatcher(None, wake_phrase, text).ratio() >= 0.78

    def remove_wake_word(self, text: str | None) -> str:

        if not text:
            return ""

        text = clean_recognized_text(text, self.corrections)

        aliases = set(self.config.speech.get("wake_aliases", [self.config.wake_word]))
        aliases.add(self.config.speech.get("wake_phrase", "hey jarvis"))

        for alias in sorted(aliases, key=len, reverse=True):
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

    def speak(self, text: str) -> bool:
        print(f"JARVIS: {text}")
        self._last_voice_error = None
        if not self.initialize_voice_output():
            self._last_voice_error = (
                "No speech output backend is available. Install pyttsx3, or enable "
                "online Edge TTS and install edge-tts plus pygame."
            )
            print(f"Voice output unavailable: {self._last_voice_error}")
            self._notify_status("Output unavailable")
            return False

        with self._speech_worker_lock:
            if self._speech_worker_thread is None or not self._speech_worker_thread.is_alive():
                self._speech_worker_thread = threading.Thread(
                    target=self._speech_worker,
                    name="JARVIS-Speech",
                    daemon=True,
                )
                self._speech_worker_thread.start()

        completed = threading.Event()
        errors: list[str] = []
        self._speech_cancelled.clear()
        self._speech_queue.put((text, completed, errors))
        if not completed.wait(timeout=float(self.config.speech.get("tts_timeout_seconds", 45))):
            self._last_voice_error = "Speech output timed out."
            self.stop_speaking()
            print(f"Voice output failed: {self._last_voice_error}")
            self._notify_status("Output unavailable")
            return False
        if errors:
            self._last_voice_error = errors[0]
            print(f"Voice output failed: {self._last_voice_error}")
            self._notify_status("Output unavailable")
            return False
        return True

    def stop_speaking(self) -> None:
        self._speech_cancelled.set()
        if pygame is not None and pygame.mixer.get_init():
            pygame.mixer.music.stop()
        if self.tts_engine is not None:
            try:
                self.tts_engine.stop()
            except Exception as exc:
                print(f"Could not interrupt offline speech: {type(exc).__name__}: {exc}")

    def close(self) -> None:
        self.stop_speaking()
        self._speech_queue.put(None)
        if self._speech_worker_thread is not None:
            self._speech_worker_thread.join(timeout=2)

    def _speech_worker(self) -> None:
        com_initialized = False
        if os.name == "nt":
            try:
                import pythoncom

                pythoncom.CoInitialize()
                com_initialized = True
            except Exception as exc:
                print(f"Could not initialize Windows speech thread: {type(exc).__name__}: {exc}")
        while True:
            request = self._speech_queue.get()
            if request is None:
                break
            text, completed, errors = request
            self._notify_status("Speaking")
            try:
                self._speak_blocking(text)
            except Exception as exc:
                errors.append(f"{type(exc).__name__}: {exc}")
            finally:
                completed.set()
                self._notify_status("Idle")
        if self.tts_engine is not None:
            try:
                self.tts_engine.stop()
            except Exception as exc:
                print(f"Could not stop offline voice engine: {type(exc).__name__}: {exc}")
            self.tts_engine = None
        if com_initialized:
            import pythoncom

            pythoncom.CoUninitialize()

    def _speak_blocking(self, text: str) -> None:
        speech = self.config.speech
        is_bengali = any("\u0980" <= character <= "\u09ff" for character in text)
        voice_gender = speech.get("voice_gender", "female").lower()
        if speech.get("tts_engine", "pyttsx3") == "pyttsx3" and pyttsx3 is not None:
            try:
                if self.tts_engine is None:
                    self.tts_engine = pyttsx3.init()
                voice_id = self._sapi_voice_id(self.tts_engine, is_bengali, voice_gender)
                if voice_id is None and is_bengali:
                    raise RuntimeError(
                        "No Bengali Windows voice is installed. Enable online Edge TTS "
                        "or install a Bengali Windows speech voice."
                    )
                if voice_id:
                    self.tts_engine.setProperty("voice", voice_id)
                speed = max(0.5, min(2.0, float(speech.get("speech_rate", 1.0))))
                volume = max(0.0, min(1.0, float(speech.get("speech_volume", 1.0))))
                self.tts_engine.setProperty("rate", int(speech.get("pyttsx3_rate", 185) * speed))
                self.tts_engine.setProperty("volume", volume)
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
                return
            except Exception as exc:
                self.tts_engine = None
                if not speech.get("allow_online_tts", False):
                    raise RuntimeError(f"Offline speech failed: {exc}") from exc

        if not speech.get("allow_online_tts", False):
            raise RuntimeError("Online speech is disabled and no suitable offline voice is available.")
        asyncio.run(self._speak_async(text, is_bengali, voice_gender))

    def _sapi_voice_id(self, engine: object, is_bengali: bool, gender: str) -> str | None:
        voices = engine.getProperty("voices")
        language_marker = "bn" if is_bengali else "en"
        matching = []
        for voice in voices:
            language_data = " ".join(str(value) for value in getattr(voice, "languages", []))
            identity = f"{voice.id} {voice.name} {language_data}".lower()
            if language_marker in identity:
                matching.append(voice)
        if not matching:
            return None
        gender_matches = [
            voice for voice in matching
            if gender in f"{getattr(voice, 'gender', '')} {voice.name}".lower()
        ]
        if gender_matches:
            return gender_matches[0].id
        configured_id = None if is_bengali else self.config.speech.get("voice_id")
        if configured_id:
            for voice in matching:
                if voice.id == configured_id:
                    return voice.id
        return matching[0].id

    def _recognize_audio(self, audio: sr.AudioData) -> str | None:
        provider = self.config.speech.get("recognition_provider", "vosk").lower()
        if provider == "vosk":
            return self._recognize_vosk(audio)
        if provider != "google":
            raise RuntimeError(f"Unsupported speech recognition provider: {provider}")

        configured_language = self.config.speech.get("recognition_language", "auto")
        if configured_language == "auto":
            languages = self.config.speech.get(
                "recognition_languages",
                ["bn-BD", "en-IN"],
            )
        else:
            languages = [
                configured_language,
                self.config.speech.get("recognition_fallback_language", "en-US"),
                *self.config.speech.get("recognition_extra_languages", []),
            ]

        alternatives: list[tuple[float, str]] = []
        for language in dict.fromkeys(languages):
            try:
                result = self.recognizer.recognize_google(
                    audio,
                    language=language,
                    show_all=True,
                )
            except sr.UnknownValueError:
                continue
            except sr.RequestError as exc:
                print(f"Online speech recognition failed ({language}): {exc}")
                self._notify_status("Recognition unavailable")
                continue
            except OSError as exc:
                print(f"Online speech recognition failed ({language}): {exc}")
                self._notify_status("Recognition unavailable")
                continue
            if isinstance(result, str):
                result = {"alternative": [{"transcript": result}]}
            for alternative in result.get("alternative", []):
                transcript = normalize(str(alternative.get("transcript", "")))
                if not transcript:
                    continue
                confidence = float(alternative.get("confidence", 0.0))
                letters = [character for character in transcript if character.isalpha()]
                if language.lower().startswith("bn"):
                    language_fit = sum("\u0980" <= c <= "\u09ff" for c in letters) / max(len(letters), 1)
                else:
                    language_fit = sum("a" <= c <= "z" for c in letters) / max(len(letters), 1)
                alternatives.append((confidence + language_fit * 0.1, transcript))
        if not alternatives:
            return None
        return max(alternatives, key=lambda match: match[0])[1]

    def _recognize_vosk(self, audio: sr.AudioData, grammar: list[str] | None = None) -> str | None:
        if vosk is None:
            raise RuntimeError("Offline voice recognition needs the Vosk package.")
        if self._vosk_model is None:
            model_path = bundled_resource_path("models/vosk-model-small-en-us-0.15")
            if not model_path.is_dir():
                raise RuntimeError(
                    "The offline speech model is missing. Reinstall JARVIS or run the model setup."
                )
            vosk.SetLogLevel(-1)
            self._vosk_model = vosk.Model(str(model_path))
        if grammar:
            recognizer = vosk.KaldiRecognizer(
                self._vosk_model,
                16000,
                json.dumps(grammar),
            )
        else:
            recognizer = vosk.KaldiRecognizer(self._vosk_model, 16000)
        recognizer.AcceptWaveform(audio.get_raw_data(convert_rate=16000, convert_width=2))
        result = json.loads(recognizer.FinalResult())
        text = normalize(str(result.get("text", "")))
        return text or None

    async def _speak_async(self, text: str, is_bengali: bool, gender: str) -> None:

        if edge_tts is None or pygame is None:
            print(
                "Voice output unavailable: install edge-tts and pygame, "
                "or use pyttsx3."
            )
            return

        speech = self.config.speech

        voice_key = "bengali" if is_bengali else "english"
        voice = speech.get(
            f"{voice_key}_{gender}_voice",
            (
                "bn-BD-NabanitaNeural" if gender == "female" else "bn-BD-PradeepNeural"
            ) if is_bengali else (
                "en-US-JennyNeural" if gender == "female" else "en-US-GuyNeural"
            ),
        )
        rate = max(0.5, min(2.0, float(speech.get("speech_rate", 1.0))))
        volume = max(0.0, min(1.0, float(speech.get("speech_volume", 1.0))))

        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate=f"{int((rate - 1.0) * 100):+d}%",
            volume=f"{int((volume - 1.0) * 100):+d}%",
        )

        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=".mp3"
        ) as file:
            temp_path = Path(file.name)

        try:
            await asyncio.wait_for(
                communicate.save(str(temp_path)),
                timeout=float(speech.get("tts_timeout_seconds", 45)),
            )

            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
            pygame.mixer.music.load(str(temp_path))
            pygame.mixer.music.play()

            while pygame.mixer.music.get_busy():
                if self._speech_cancelled.is_set():
                    pygame.mixer.music.stop()
                    return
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
