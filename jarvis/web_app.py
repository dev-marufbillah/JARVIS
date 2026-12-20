from __future__ import annotations

import threading
import webbrowser

import psutil
from flask import Flask, jsonify, render_template, request

from jarvis.assistant import JarvisAssistant
from jarvis.config import JarvisConfig


def create_app(config: JarvisConfig) -> Flask:
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    assistant = JarvisAssistant(config)
    assistant.safety.listen_for_confirmation = lambda _action: None

    @app.get("/")
    def dashboard():
        return render_template("index.html")

    @app.get("/api/status")
    def status():
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        battery = psutil.sensors_battery()
        return jsonify({
            "online": True,
            "assistant": config.assistant_name,
            "user": config.user_name,
            "provider": config.ai.get("local_provider", "ollama"),
            "model": config.ai.get("local_model", "not configured"),
            "cpu": round(psutil.cpu_percent(interval=0.2), 1),
            "ram": round(memory.percent, 1),
            "disk": round(disk.percent, 1),
            "battery": round(battery.percent, 1) if battery else None,
            "microphone": assistant.speech.microphone_status,
        })

    @app.post("/api/chat")
    def chat():
        payload = request.get_json(silent=True) or {}
        message = str(payload.get("message", "")).strip()
        if not message:
            return jsonify({"error": "Message is required"}), 400
        return jsonify({"reply": assistant.handle_text(message)})

    @app.post("/api/action")
    def action():
        payload = request.get_json(silent=True) or {}
        action_name = str(payload.get("action", "")).strip().lower()
        if action_name in {"lock", "terminal"} and not config.safety.get("automation_enabled", False):
            return jsonify({"error": "Desktop control is disabled in JARVIS settings"}), 403
        actions = {
            "status": assistant.system.system_status,
            "lock": assistant.system.lock_screen,
            "terminal": assistant.system.open_terminal,
            "emergency_stop": assistant.system.emergency_stop,
        }
        if action_name not in actions:
            return jsonify({"error": "Unknown action"}), 400
        return jsonify({"reply": actions[action_name]()})

    @app.post("/api/emergency-stop")
    def emergency_stop():
        assistant.off_mode = True
        return jsonify({"reply": assistant.system.emergency_stop()})

    return app


def run_ui(config: JarvisConfig, host: str = "127.0.0.1", port: int = 5050) -> None:
    app = create_app(config)
    thread = threading.Thread(
        target=lambda: webbrowser.open(f"http://{host}:{port}"),
        daemon=True,
    )
    thread.start()
    app.run(host=host, port=port, debug=False, use_reloader=False)
