from pathlib import Path

from jarvis.config import JarvisConfig, load_config
from jarvis.memory import StructuredMemory
from jarvis.safety import SafetyManager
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
    manager = SafetyManager(config, lambda: None, lambda _: None)
    assert manager.confirm("test action")
