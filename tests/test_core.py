from pathlib import Path

from jarvis.config import JarvisConfig, load_config
from jarvis.commands import CommandRouter
from jarvis.memory import StructuredMemory
from jarvis.safety import SafetyManager
from jarvis.speech import SpeechEngine
from jarvis.system_control import SystemController


def test_config_loads_existing_and_example_files():
    config = load_config("config.json")
    assert config.assistant_name
    assert config.path("desktop").is_absolute()
    assert config.path("brain_file").is_absolute()
    assert load_config("config.example.json").wake_word == "jarvis"


def test_structured_memory_rejects_credentials(tmp_path: Path):
    store = StructuredMemory(tmp_path / "memory.json")
    store.set("language", "English")
    assert store.get("language") == "English"
    try:
        store.set("login", "password: hunter2")
    except ValueError:
        pass
    else:
        assert False, "Sensitive memory should be rejected"


def test_command_allowlist_blocks_arbitrary_commands(tmp_path: Path):
    raw = {"paths": {"activity_log": str(tmp_path / "activity.log")}}
    controller = SystemController(JarvisConfig(raw))
    result = controller.run_command("calc.exe")
    assert "allowlist" in result
    assert (tmp_path / "activity.log").exists()


def test_safety_confirmation_can_be_disabled():
    config = JarvisConfig({"safety": {"require_confirmation": False}})
    manager = SafetyManager(config, lambda _action: None, lambda _: None)
    assert manager.confirm("test action")


def test_desktop_listening_and_startup_are_opt_in():
    speech = load_config("config.example.json").speech
    assert speech["always_listening"] is False
    assert speech["wake_enabled"] is False
    assert speech["background_enabled"] is False
    assert speech["start_with_windows"] is False
    assert load_config("config.example.json").safety["automation_enabled"] is False


def test_frozen_configuration_and_data_are_user_scoped(tmp_path: Path, monkeypatch):
    import sys

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))
    config = load_config()
    assert (tmp_path / "JARVIS" / "config.json").exists()
    assert config.path("memory_file") == tmp_path / "JARVIS" / "data" / "memory.json"


def test_wake_phrase_requires_hey_jarvis():
    engine = SpeechEngine(JarvisConfig({"speech": {"wake_phrase": "hey jarvis"}}))
    assert engine.has_wake_word("hey jarvis")
    assert not engine.has_wake_word("jarvis")
    assert not engine.has_wake_word("what time is it")
    assert not engine._microphone_initialized


def test_desktop_control_needs_explicit_permission():
    denied_config = JarvisConfig({"safety": {"automation_enabled": False}})
    denied = CommandRouter(
        None, None, None,
        SafetyManager(denied_config, lambda _action: None, lambda _: None),
    )
    assert "Desktop control is disabled" in denied.handle("open notepad")

    allowed_config = JarvisConfig({"safety": {"automation_enabled": True}})

    class StubSystem:
        app_index = {}

        def open_app(self, app_name: str) -> str:
            return f"Opening {app_name}"

    allowed = CommandRouter(
        StubSystem(), None, None,
        SafetyManager(allowed_config, lambda _action: None, lambda _: None),
    )
    assert allowed.handle("open notepad") == "Opening notepad"
