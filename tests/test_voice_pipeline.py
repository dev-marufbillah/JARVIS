from pathlib import Path

from jarvis.ai import AIAssistant
from jarvis.commands import CommandRouter
from jarvis.config import JarvisConfig
from jarvis.memory import SessionMemory
from jarvis.safety import SafetyManager
from jarvis.speech import SpeechEngine
from jarvis.system_control import SystemController


def _router(config, system):
    safety = SafetyManager(config, lambda _action: None, lambda _text: None)
    return CommandRouter(system, None, None, safety)


def test_microphone_status_reflects_capture_state(monkeypatch):
    config = JarvisConfig({"speech": {"recognition_provider": "vosk"}})
    engine = SpeechEngine(config)
    statuses = []

    class Microphone:
        def __enter__(self):
            return object()

        def __exit__(self, *_args):
            return None

    class Recognizer:
        def listen(self, _source, **_kwargs):
            assert engine.microphone_status == "Capturing"
            return object()

    engine.set_status_callback(statuses.append)
    engine.microphone = Microphone()
    engine.recognizer = Recognizer()
    engine._microphone_initialized = True
    monkeypatch.setattr(engine, "initialize_microphone", lambda: True)
    monkeypatch.setattr(engine, "_recognize_audio", lambda _audio: "open chrome")

    assert engine.microphone_status == "Ready"
    assert engine.listen_once() == "open chrome"
    assert statuses == ["Capturing", "Ready"]
    assert engine.microphone_status == "Ready"


def test_google_auto_recognition_prefers_bengali_transcript():
    config = JarvisConfig({
        "speech": {
            "recognition_provider": "google",
            "recognition_language": "auto",
            "recognition_languages": ["en-IN", "bn-BD"],
        },
    })
    engine = SpeechEngine(config)

    class Recognizer:
        def recognize_google(self, _audio, language, show_all):
            assert show_all is True
            if language == "bn-BD":
                return {"alternative": [{"transcript": "ক্রোম খোলো", "confidence": 0.9}]}
            return {"alternative": [{"transcript": "Chrome kholo", "confidence": 0.2}]}

    engine.recognizer = Recognizer()
    assert engine._recognize_audio(object()) == "ক্রোম খোলো"


def test_google_mixed_bangla_english_recognition_is_separate_and_explicit():
    config = JarvisConfig({
        "speech": {
            "recognition_provider": "google",
            "recognition_language": "auto",
            "recognition_languages": ["bn-BD", "en-IN"],
        },
    })
    engine = SpeechEngine(config)

    class Recognizer:
        def recognize_google(self, _audio, language, show_all):
            assert show_all is True
            if language == "bn-BD":
                return {
                    "alternative": [
                        {"transcript": "ক্রোম open করে দাও", "confidence": 0.91},
                    ],
                }
            return {
                "alternative": [
                    {"transcript": "open chrome please", "confidence": 0.88},
                ],
            }

    engine.recognizer = Recognizer()
    heard = engine._recognize_audio(object())
    assert heard in {"ক্রোম open করে দাও", "open chrome please"}
    assert engine.config.speech["recognition_language"] == "auto"


def test_bengali_and_mixed_pc_commands_route_to_real_app_tool():
    config = JarvisConfig({
        "safety": {"automation_enabled": True, "require_confirmation": False},
    })

    class System:
        app_index = {}

        def open_app(self, app_name):
            return f"Opening {app_name}, AK."

    router = _router(config, System())
    assert router.handle("ক্রোম খোলো") == "chrome চালু করছি।"
    assert router.handle("Chrome kholo") == "chrome চালু করছি।"
    assert router.handle("ক্রোম open করে দাও") == "chrome চালু করছি।"


def test_bengali_screenshot_requires_confirmation_before_capture():
    config = JarvisConfig({
        "safety": {"automation_enabled": True, "require_confirmation": True},
    })
    prompts = []

    class System:
        app_index = {}

        def take_screenshot(self):
            raise AssertionError("A cancelled screenshot must not run")

    safety = SafetyManager(
        config,
        lambda action: prompts.append(action) or None,
        lambda text: prompts.append(text),
    )
    router = CommandRouter(System(), None, None, safety)
    assert router.handle("স্ক্রিনশট নাও") == "স্ক্রিনশট নেওয়া বাতিল করেছি।"
    assert any("private information" in prompt for prompt in prompts)


def test_direct_file_lookup_and_folder_traversal_guard(tmp_path: Path):
    documents = tmp_path / "Documents"
    downloads = tmp_path / "Downloads"
    desktop = tmp_path / "Desktop"
    for folder in (documents, downloads, desktop):
        folder.mkdir()
    file_path = documents / "report.txt"
    file_path.write_text("test", encoding="utf-8")
    config = JarvisConfig({
        "paths": {
            "desktop": str(desktop),
            "documents": str(documents),
            "downloads": str(downloads),
        },
    })
    controller = SystemController(config)

    assert controller.find_file(str(file_path)) == file_path
    result = controller.create_folder("..\\Outside")
    assert "without a path" in result
    assert not (tmp_path / "Outside").exists()


def test_desktop_shortcut_discovery_does_not_recurse_into_user_desktop(tmp_path: Path, monkeypatch):
    home = tmp_path / "home"
    desktop = home / "Desktop"
    nested_desktop = desktop / "Projects" / "large-tree"
    start_menu = tmp_path / "appdata" / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    nested_menu = start_menu / "Tools"
    public_desktop = tmp_path / "public" / "Desktop"
    for folder in (nested_desktop, nested_menu, public_desktop):
        folder.mkdir(parents=True)
    (desktop / "Desktop Shortcut.lnk").touch()
    (nested_desktop / "Nested Shortcut.lnk").touch()
    (nested_menu / "Start Menu Shortcut.lnk").touch()
    (public_desktop / "Public Shortcut.lnk").touch()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path / "programdata"))
    monkeypatch.setenv("PUBLIC", str(tmp_path / "public"))

    controller = SystemController.__new__(SystemController)
    shortcuts = controller._start_menu_shortcuts()

    assert "desktop shortcut" in shortcuts
    assert "public shortcut" in shortcuts
    assert "start menu shortcut" in shortcuts
    assert "nested shortcut" not in shortcuts


def test_ai_history_does_not_duplicate_current_user_turn(tmp_path):
    memory = SessionMemory()
    memory.add("user", "What is recursion?")
    memory.add("assistant", "A function calling itself.")
    memory.add("user", "What is recursion?")
    assistant = AIAssistant(
        JarvisConfig({"paths": {"brain_file": str(tmp_path / "brain.json")}}),
        memory,
    )

    assert assistant._conversation_history("What is recursion?") == [
        {"role": "user", "content": "What is recursion?"},
        {"role": "assistant", "content": "A function calling itself."},
    ]
