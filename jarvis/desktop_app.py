from __future__ import annotations

import threading
import tkinter as tk
import time
import datetime
import socket
from tkinter import messagebox, scrolledtext, ttk
from pathlib import Path
from typing import Callable

import psutil
import pystray
from PIL import Image, ImageDraw

from jarvis.assistant import JarvisAssistant
from jarvis.config import JarvisConfig, save_config
from jarvis.credentials import delete_api_key, save_api_key
from jarvis.installer_shutdown import InstallerShutdownSignal
from jarvis.startup import set_startup_enabled, startup_enabled
from jarvis.ui_components import HolographicVisualizer


class JarvisDesktopApp:
    def __init__(self, config: JarvisConfig, start_hidden: bool = False) -> None:
        self.config = config
        self.config.speech.setdefault("recognition_provider", "vosk")
        self._installer_shutdown_signal = InstallerShutdownSignal()
        self.assistant = JarvisAssistant(config)
        self.root = tk.Tk()
        self.root.title("JARVIS Desktop Assistant")
        self.root.geometry("1360x860")
        self.root.minsize(1020, 680)
        self.root.configure(bg="#070b17")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()
        self._listener_thread: threading.Thread | None = None
        self._permission_granted = False
        self._exiting = False
        self._active_page = "Dashboard"
        self._ui_mode = "IDLE"
        self._activity_entries: list[str] = []
        self._tray = pystray.Icon(
            "JARVIS",
            self._make_icon(),
            "JARVIS Desktop Assistant",
            menu=pystray.Menu(
                pystray.MenuItem("Open JARVIS", self._tray_show),
                pystray.MenuItem("Start listening", self._tray_start),
                pystray.MenuItem("Pause listening", self._tray_pause),
                pystray.MenuItem("Resume listening", self._tray_resume),
                pystray.MenuItem("Emergency stop", self._tray_emergency),
                pystray.MenuItem("Exit", self._tray_exit),
            ),
        )

        speech = self.config.speech
        self.status_var = tk.StringVar(value="Idle · microphone off")
        self.microphone_var = tk.StringVar(value="MICROPHONE OFF")
        self.language_var = tk.StringVar(value=speech.get("recognition_language", "auto"))
        self.gender_var = tk.StringVar(value=speech.get("voice_gender", "female"))
        self.timeout_var = tk.IntVar(value=int(speech.get("conversation_timeout_seconds", 12)))
        self.rate_var = tk.DoubleVar(value=float(speech.get("speech_rate", 1.0)))
        self.volume_var = tk.DoubleVar(value=float(speech.get("speech_volume", 1.0)))
        self.cpu_var = tk.StringVar(value="CPU  --")
        self.ram_var = tk.StringVar(value="RAM  --")
        self.disk_var = tk.StringVar(value="Disk  --")
        self.network_var = tk.StringVar(value="Network checking")
        self.provider_status_var = tk.StringVar(value="")
        self.clock_var = tk.StringVar()
        self.connection_var = tk.StringVar(value="LOCAL SYSTEM")
        self.keep_in_tray_var = tk.BooleanVar(value=bool(speech.get("background_enabled", False)))
        self.startup_var = tk.BooleanVar(value=startup_enabled())
        self.wake_on_launch_var = tk.BooleanVar(value=bool(speech.get("wake_enabled", False)))
        self.speak_responses_var = tk.BooleanVar(value=bool(speech.get("speak_responses", True)))
        self.online_tts_var = tk.BooleanVar(value=bool(speech.get("allow_online_tts", False)))
        self.automation_var = tk.BooleanVar(value=bool(config.safety.get("automation_enabled", False)))
        self.provider_var = tk.StringVar(value=speech.get("recognition_provider", "vosk"))
        self.ai_provider_var = tk.StringVar(value=config.ai.get("local_provider", "ollama"))
        self.ai_model_var = tk.StringVar(value=config.ai.get("local_model", "qwen2.5:0.5b"))
        self.ai_url_var = tk.StringVar(value=config.ai.get("openai_compatible_url", ""))
        self.wake_phrase_var = tk.StringVar(value=speech.get("wake_phrase", "hey jarvis"))
        self._build_ui()
        self._refresh_provider_status()
        self.assistant.speech.set_status_callback(self._speech_status_callback)
        self.assistant.safety.listen_for_confirmation = self._request_confirmation
        self._tray.run_detached()

        if start_hidden:
            self.root.withdraw()
        if self.wake_on_launch_var.get():
            self.root.after(500, lambda: self.start_listening(consented=True))
        self.root.after(700, self._refresh_system_status)
        self.root.after(80, self._animate_visualizer)
        self.root.after(200, self._poll_installer_shutdown)

    def run(self) -> None:
        self.root.mainloop()

    def _build_ui(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background="#0a1020")
        style.configure("Card.TFrame", background="#101a2d")
        style.configure("TLabel", background="#0a1020", foreground="#e9f1ff", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 22), foreground="#f4f8ff")
        style.configure("Muted.TLabel", foreground="#91a2bc")
        style.configure("TButton", font=("Segoe UI", 9), padding=(10, 7), background="#16233a", foreground="#dce8f8")
        style.map("TButton", background=[("active", "#223756")])
        style.configure("Accent.TButton", background="#1269cb", foreground="#ffffff", borderwidth=0)
        style.map("Accent.TButton", background=[("active", "#258eea")])
        style.configure("Danger.TButton", background="#632c47", foreground="#ffe7ef", borderwidth=0)
        style.map("Danger.TButton", background=[("active", "#89354c")])
        style.configure("Dark.TCombobox", fieldbackground="#111b30", background="#111b30", foreground="#f4f8ff")

        shell = tk.Frame(self.root, bg="#0a1020")
        shell.pack(fill="both", expand=True)
        sidebar = tk.Frame(shell, bg="#080d19", width=204, highlightbackground="#18243a", highlightthickness=1)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        brand = tk.Frame(sidebar, bg="#080d19")
        brand.pack(fill="x", padx=18, pady=(18, 22))
        tk.Label(brand, text="◈", bg="#080d19", fg="#55d5ff", font=("Segoe UI", 24, "bold")).pack(side="left")
        brand_copy = tk.Frame(brand, bg="#080d19")
        brand_copy.pack(side="left", padx=(9, 0))
        tk.Label(brand_copy, text="JARVIS", bg="#080d19", fg="#f0f5ff", font=("Segoe UI Semibold", 15)).pack(anchor="w")
        tk.Label(brand_copy, text="COMMAND CENTER", bg="#080d19", fg="#7e8da8", font=("Segoe UI", 7, "bold")).pack(anchor="w")

        self.nav_buttons: dict[str, tk.Button] = {}
        for title, symbol in (
            ("Dashboard", "⌂"),
            ("AI Chat", "◉"),
            ("Voice Assistant", "◌"),
            ("PC Control", "⌁"),
            ("Applications", "▦"),
            ("File Manager", "▤"),
            ("System Monitor", "▥"),
            ("Memory", "◇"),
            ("Settings", "⚙"),
        ):
            button = tk.Button(
                sidebar,
                text=f"{symbol}  {title}",
                anchor="w",
                command=lambda page=title: self._show_page(page),
                bg="#142c4a" if title == "Dashboard" else "#080d19",
                fg="#eff4ff" if title == "Dashboard" else "#91a3bd",
                activebackground="#182443",
                activeforeground="#ffffff",
                relief="flat",
                borderwidth=0,
                font=("Segoe UI Semibold", 9),
                padx=16,
                pady=10,
                cursor="hand2",
            )
            button.pack(fill="x", padx=10, pady=2)
            button.bind("<Enter>", lambda _event, item=button: self._nav_hover(item, True))
            button.bind("<Leave>", lambda _event, item=button, key=title: self._nav_hover(item, key == self._active_page))
            self.nav_buttons[title] = button

        tk.Frame(sidebar, bg="#18243a", height=1).pack(fill="x", padx=14, pady=(18, 14))
        tk.Label(sidebar, text="AGENT STATUS", bg="#080d19", fg="#7889a7", font=("Segoe UI", 7, "bold")).pack(anchor="w", padx=18)
        tk.Label(sidebar, textvariable=self.microphone_var, bg="#080d19", fg="#8fa3bf", font=("Segoe UI Semibold", 8)).pack(anchor="w", padx=18, pady=(7, 0))
        tk.Label(sidebar, text="●  Consent-based mic", bg="#080d19", fg="#667791", font=("Segoe UI", 8)).pack(anchor="w", padx=18, pady=(3, 0))
        tk.Frame(sidebar, bg="#18243a", height=1).pack(fill="x", padx=14, pady=(16, 12))
        tk.Label(sidebar, text="AGENT EVOLUTION", bg="#080d19", fg="#7889a7", font=("Segoe UI", 7, "bold")).pack(anchor="w", padx=18)
        evolution = tk.Frame(sidebar, bg="#0d1729", highlightbackground="#192944", highlightthickness=1)
        evolution.pack(fill="x", padx=12, pady=(9, 0))
        tk.Label(evolution, text="◉", bg="#0d1729", fg="#8d75ff", font=("Segoe UI", 20)).pack(side="left", padx=10)
        tk.Label(evolution, text="Local assistant\nPC control gated", bg="#0d1729", fg="#9baec8", font=("Segoe UI", 8), justify="left").pack(side="left", pady=9)

        main = tk.Frame(shell, bg="#0a1020")
        main.pack(side="left", fill="both", expand=True)
        header = tk.Frame(main, bg="#0a1020", height=76, highlightbackground="#18243a", highlightthickness=1)
        header.pack(fill="x")
        header.pack_propagate(False)
        header_titles = tk.Frame(header, bg="#0a1020")
        header_titles.pack(side="left", fill="y", padx=26)
        self.page_title = tk.StringVar(value="JARVIS COMMAND CENTER")
        tk.Label(header_titles, textvariable=self.page_title, bg="#0a1020", fg="#f3f7ff", font=("Segoe UI Semibold", 15)).pack(anchor="w", pady=(12, 0))
        tk.Label(header_titles, text="Personal intelligence · system control", bg="#0a1020", fg="#7386a1", font=("Segoe UI", 8)).pack(anchor="w")
        top_info = tk.Frame(header, bg="#0a1020")
        top_info.pack(side="right", padx=14, pady=10)
        tk.Label(top_info, textvariable=self.clock_var, bg="#0a1020", fg="#c0cde0", font=("Segoe UI Semibold", 9)).pack(side="left", padx=9)
        self.online_dot = tk.Label(top_info, text="●", bg="#0a1020", fg="#31d995", font=("Segoe UI", 9))
        self.online_dot.pack(side="left", padx=(8, 4))
        tk.Label(top_info, textvariable=self.connection_var, bg="#0a1020", fg="#93a6c0", font=("Segoe UI", 8)).pack(side="left", padx=(0, 8))
        tk.Label(top_info, textvariable=self.microphone_var, bg="#111b30", fg="#e7eefb", font=("Segoe UI Semibold", 8), padx=9, pady=7).pack(side="left", padx=6)
        ttk.Button(top_info, text="⚙", width=3, command=lambda: self._show_page("Settings")).pack(side="left", padx=4)
        ttk.Button(top_info, text="—", width=3, command=self.root.iconify).pack(side="left", padx=(4, 0))

        body = tk.Frame(main, bg="#0a1020")
        body.pack(fill="both", expand=True)
        self.page_host = tk.Frame(body, bg="#0a1020")
        self.page_host.pack(side="left", fill="both", expand=True, padx=(18, 12), pady=14)
        self.right_rail = tk.Frame(body, bg="#0a1020", width=242)
        self.right_rail.pack(side="right", fill="y", padx=(0, 14), pady=14)
        self.right_rail.pack_propagate(False)
        self._build_right_rail()

        self.dashboard_tab = tk.Frame(self.page_host, bg="#0a1020")
        self.chat_tab = tk.Frame(self.page_host, bg="#0a1020")
        self.voice_tab = tk.Frame(self.page_host, bg="#0a1020")
        self.pc_control_tab = tk.Frame(self.page_host, bg="#0a1020")
        self.applications_tab = tk.Frame(self.page_host, bg="#0a1020")
        self.file_manager_tab = tk.Frame(self.page_host, bg="#0a1020")
        self.system_monitor_tab = tk.Frame(self.page_host, bg="#0a1020")
        self.settings_tab = tk.Frame(self.page_host, bg="#0a1020")
        self.memory_tab = tk.Frame(self.page_host, bg="#0a1020")
        self._pages = {
            "Dashboard": self.dashboard_tab,
            "AI Chat": self.chat_tab,
            "Voice Assistant": self.voice_tab,
            "PC Control": self.pc_control_tab,
            "Applications": self.applications_tab,
            "File Manager": self.file_manager_tab,
            "System Monitor": self.system_monitor_tab,
            "Settings": self.settings_tab,
            "Memory": self.memory_tab,
        }
        self._build_dashboard()
        self._build_chat()
        self._build_voice()
        self._build_pc_control()
        self._build_applications()
        self._build_file_manager()
        self._build_system_monitor()
        self._build_settings()
        self._build_memory()
        self._show_page("Dashboard")
        self.root.bind("<Configure>", self._on_window_resize)

    def _build_dashboard(self) -> None:
        self.dashboard_tab.grid_columnconfigure(0, weight=6)
        self.dashboard_tab.grid_columnconfigure(1, weight=5)
        self.dashboard_tab.grid_rowconfigure(1, weight=1)
        tk.Label(
            self.dashboard_tab,
            text=f"Good day, {self.config.user_name}.",
            bg="#0a1020", fg="#f2f6ff", font=("Segoe UI Semibold", 20),
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Label(
            self.dashboard_tab,
            text="Your intelligence workspace · Private by default · Voice activation is always under your control",
            bg="#0a1020", fg="#8393ad", font=("Segoe UI", 9),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(32, 14))

        visual_card = self._card(self.dashboard_tab)
        visual_card.grid(row=1, column=0, sticky="nsew", padx=(0, 10), pady=(0, 10))
        visual_header = tk.Frame(visual_card, bg="#101a2d")
        visual_header.pack(fill="x", padx=16, pady=(14, 0))
        tk.Label(visual_header, text="JARVIS NEURAL CORE", bg="#101a2d", fg="#e4edfc", font=("Segoe UI Semibold", 10)).pack(side="left")
        tk.Label(visual_header, text="LOCAL · STATE AWARE", bg="#101a2d", fg="#5cc9ff", font=("Segoe UI Semibold", 7)).pack(side="right")
        tk.Label(visual_card, text="Neural interface · status-linked visualization", bg="#101a2d", fg="#7f91ae", font=("Segoe UI", 8)).pack(anchor="w", padx=16, pady=(3, 0))
        self.visualizer_canvas = HolographicVisualizer(visual_card, height=370)
        self.visualizer_canvas.pack(fill="both", expand=True, padx=4, pady=(2, 0))
        state_row = tk.Frame(visual_card, bg="#101a2d")
        state_row.pack(fill="x", padx=16, pady=(0, 12))
        self.action_state = tk.Label(state_row, text="IDLE", bg="#101a2d", fg="#59c9ff", font=("Segoe UI Semibold", 11))
        self.action_state.pack(side="left")
        tk.Label(state_row, textvariable=self.status_var, bg="#101a2d", fg="#8fa2bd", font=("Segoe UI", 8)).pack(side="left", padx=12)

        conversation_card = self._card(self.dashboard_tab)
        conversation_card.grid(row=1, column=1, sticky="nsew", padx=(10, 0), pady=(0, 10))
        tk.Label(conversation_card, text="LIVE CONVERSATION", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 10)).pack(anchor="w", padx=14, pady=(14, 8))
        self.dashboard_transcript = scrolledtext.ScrolledText(
            conversation_card,
            wrap="word",
            state="disabled",
            bg="#0b1424",
            fg="#e7eefb",
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 9),
            padx=12,
            pady=12,
            borderwidth=0,
            height=12,
        )
        self.dashboard_transcript.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        self.dashboard_transcript.tag_configure("user", foreground="#71d5ff", font=("Segoe UI Semibold", 9))
        self.dashboard_transcript.tag_configure("assistant", foreground="#b89cff", font=("Segoe UI Semibold", 9))
        self.dashboard_transcript.tag_configure("message", foreground="#dce8f8", font=("Segoe UI", 9), lmargin1=9, lmargin2=9, spacing3=8)
        self.dashboard_transcript.configure(state="normal")
        self.dashboard_transcript.insert("end", "JARVIS\n", "assistant")
        self.dashboard_transcript.insert("end", "Ready when you are. Say “Hey JARVIS” or type a request below.\n\n", "message")
        self.dashboard_transcript.configure(state="disabled")
        input_row = tk.Frame(conversation_card, bg="#101a2d")
        input_row.pack(fill="x", padx=12, pady=(0, 8))
        self.dashboard_entry = ttk.Entry(input_row)
        self.dashboard_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.dashboard_entry.bind("<Return>", lambda _event: self._send_dashboard_message())
        ttk.Button(input_row, text="Send", style="Accent.TButton", command=self._send_dashboard_message).pack(side="right")
        action_row = tk.Frame(conversation_card, bg="#101a2d")
        action_row.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(action_row, text="Start voice", command=self.start_listening).pack(side="left", padx=3)
        ttk.Button(action_row, text="Interrupt speech", command=self.assistant.speech.stop_speaking).pack(side="left", padx=3)
        ttk.Button(action_row, text="Emergency stop", style="Danger.TButton", command=self.emergency_stop).pack(side="right", padx=3)

        quick = self._card(self.dashboard_tab)
        quick.grid(row=2, column=0, columnspan=2, sticky="ew", padx=0, pady=(4, 0))
        quick_row = tk.Frame(quick, bg="#101a2d")
        quick_row.pack(fill="x", padx=12, pady=10)
        tk.Label(quick_row, text="QUICK ACCESS", bg="#101a2d", fg="#91a2bc", font=("Segoe UI Semibold", 8)).pack(side="left", padx=(4, 9))
        ttk.Button(quick_row, text="System status", command=lambda: self._run_chat_command("system status")).pack(side="left", padx=3)
        ttk.Button(quick_row, text="Applications", command=lambda: self._show_page("Applications")).pack(side="left", padx=3)
        ttk.Button(quick_row, text="File tools", command=lambda: self._show_page("File Manager")).pack(side="left", padx=3)
        ttk.Button(quick_row, text="Voice controls", command=lambda: self._show_page("Voice Assistant")).pack(side="left", padx=3)

    @staticmethod
    def _card(parent: tk.Misc) -> tk.Frame:
        return tk.Frame(parent, bg="#101a2d", highlightbackground="#1b2b47", highlightthickness=1)

    def _build_right_rail(self) -> None:
        metrics = self._card(self.right_rail)
        metrics.pack(fill="x", pady=(0, 10))
        tk.Label(metrics, text="SYSTEM TELEMETRY", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=13, pady=(12, 8))
        self.metric_values: dict[str, tk.StringVar] = {}
        self.metric_bars: dict[str, ttk.Progressbar] = {}
        for key, label, tint in (
            ("cpu", "CPU", "#50c8ff"),
            ("ram", "RAM", "#a87cff"),
            ("disk", "STORAGE", "#43d7a1"),
        ):
            row = tk.Frame(metrics, bg="#101a2d")
            row.pack(fill="x", padx=13, pady=5)
            tk.Label(row, text=label, bg="#101a2d", fg="#7789a5", font=("Segoe UI Semibold", 7)).pack(side="left")
            value = tk.StringVar(value="--%")
            self.metric_values[key] = value
            tk.Label(row, textvariable=value, bg="#101a2d", fg=tint, font=("Segoe UI Semibold", 9)).pack(side="right")
            bar = ttk.Progressbar(metrics, maximum=100, mode="determinate", length=180)
            bar.pack(fill="x", padx=13, pady=(0, 3))
            self.metric_bars[key] = bar
        self.network_var.set("Network · checking")
        tk.Label(metrics, textvariable=self.network_var, bg="#101a2d", fg="#92a8c5", font=("Segoe UI", 8), wraplength=200, justify="left").pack(anchor="w", padx=13, pady=(7, 12))

        apps_card = self._card(self.right_rail)
        apps_card.pack(fill="x", pady=(0, 10))
        tk.Label(apps_card, text="ACTIVE APPLICATIONS", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=13, pady=(12, 7))
        self.active_apps_list = tk.Listbox(
            apps_card, height=5, bg="#0b1424", fg="#a9bdd6", selectbackground="#1c3556",
            relief="flat", borderwidth=0, font=("Segoe UI", 8), activestyle="none",
        )
        self.active_apps_list.pack(fill="x", padx=10, pady=(0, 10))

        ai_card = self._card(self.right_rail)
        ai_card.pack(fill="x", pady=(0, 10))
        tk.Label(ai_card, text="AI BRAIN", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=13, pady=(11, 5))
        tk.Label(ai_card, textvariable=self.provider_status_var, bg="#101a2d", fg="#70d7ff", font=("Segoe UI Semibold", 8), wraplength=210, justify="left").pack(anchor="w", padx=13, pady=(0, 11))

        activity_card = self._card(self.right_rail)
        activity_card.pack(fill="both", expand=True)
        activity_header = tk.Frame(activity_card, bg="#101a2d")
        activity_header.pack(fill="x", padx=13, pady=(12, 6))
        tk.Label(activity_header, text="RECENT ACTIVITY", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 9)).pack(side="left")
        tk.Button(activity_header, text="View", command=lambda: self._show_page("PC Control"), bg="#101a2d", fg="#5ebdff", activebackground="#101a2d", activeforeground="#a8dfff", relief="flat", borderwidth=0, font=("Segoe UI", 8), cursor="hand2").pack(side="right")
        self.action_log = tk.Listbox(
            activity_card, bg="#0b1424", fg="#b8c8e0", selectbackground="#192e51",
            relief="flat", borderwidth=0, font=("Segoe UI", 8), height=7,
        )
        self.action_log.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.action_log.insert("end", "No recent activity")

    def _nav_hover(self, button: tk.Button, active: bool) -> None:
        if button.cget("text").split("  ", 1)[-1] == self._active_page:
            return
        button.configure(
            bg="#142c4a" if active else "#080d19",
            fg="#eff4ff" if active else "#91a3bd",
        )

    def _show_page(self, page: str) -> None:
        if page not in self._pages:
            return
        self._active_page = page
        for existing in self._pages.values():
            existing.pack_forget()
        self._pages[page].pack(fill="both", expand=True)
        self.page_title.set("JARVIS COMMAND CENTER" if page == "Dashboard" else page.upper())
        for title, button in self.nav_buttons.items():
            selected = title == page
            button.configure(
                bg="#142c4a" if selected else "#080d19",
                fg="#f3f7ff" if selected else "#91a3bd",
            )
        if page == "System Monitor":
            self._refresh_system_monitor()

    def _on_window_resize(self, event: tk.Event) -> None:
        if event.widget is not self.root:
            return
        width = event.width
        if not hasattr(self, "right_rail"):
            return
        rail_visible = bool(self.right_rail.winfo_manager())
        if width < 1160 and rail_visible:
            self.right_rail.pack_forget()
        elif width >= 1160 and not rail_visible:
            self.right_rail.pack(side="right", fill="y", padx=(0, 14), pady=14)

    def _animate_visualizer(self) -> None:
        if self._exiting:
            return
        if self.visualizer_canvas.winfo_exists():
            self.visualizer_canvas.animate()
        if self.root.winfo_exists():
            self.root.after(90, self._animate_visualizer)

    def _build_chat(self) -> None:
        self.chat_history = scrolledtext.ScrolledText(
            self.chat_tab, wrap="word", state="disabled", bg="#0d1424",
            fg="#e7eefb", insertbackground="white", relief="flat",
            font=("Segoe UI", 11), padx=22, pady=18, borderwidth=0,
        )
        self.chat_history.pack(fill="both", expand=True, pady=(0, 12))
        self.chat_history.tag_configure("user", foreground="#75cfff", font=("Segoe UI Semibold", 10))
        self.chat_history.tag_configure("assistant", foreground="#b89cff", font=("Segoe UI Semibold", 10))
        self.chat_history.tag_configure("message", foreground="#e7eefb", font=("Segoe UI", 11), lmargin1=12, lmargin2=12, spacing3=12)
        row = ttk.Frame(self.chat_tab)
        row.pack(fill="x")
        self.chat_entry = ttk.Entry(row, font=("Segoe UI", 11))
        self.chat_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.chat_entry.bind("<Return>", lambda _event: self._send_chat())
        ttk.Button(row, text="Send", style="Accent.TButton", command=self._send_chat).pack(side="right")
        tk.Label(
            self.chat_tab,
            text="Ask a question or issue a command. Voice replies follow the Speak responses setting.",
            bg="#0a1020", fg="#8293ad", font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(8, 0))

    def _build_voice(self) -> None:
        self.voice_tab.grid_columnconfigure(0, weight=1)
        self.voice_tab.grid_columnconfigure(1, weight=1)
        tk.Label(self.voice_tab, text="Voice & conversation", bg="#0a1020", fg="#f2f6ff", font=("Segoe UI Semibold", 22)).grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Label(
            self.voice_tab,
            text="Offline wake-word detection · Consecutive follow-up turns · Language and voice controls",
            bg="#0a1020", fg="#8393ad", font=("Segoe UI", 9),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(34, 18))
        controls_card = self._card(self.voice_tab)
        controls_card.grid(row=1, column=0, sticky="nsew", padx=(0, 10), pady=(0, 12))
        tk.Label(controls_card, text="LISTENING SESSION", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 11)).pack(anchor="w", padx=18, pady=(18, 8))
        tk.Label(controls_card, textvariable=self.status_var, bg="#101a2d", fg="#63d2fb", font=("Segoe UI Semibold", 12)).pack(anchor="w", padx=18, pady=(0, 12))
        controls = tk.Frame(controls_card, bg="#101a2d")
        controls.pack(anchor="w", padx=14, pady=(0, 8))
        ttk.Button(controls, text="Start listening", style="Accent.TButton", command=self.start_listening).pack(side="left", padx=4)
        ttk.Button(controls, text="Pause", command=self.pause_listening).pack(side="left", padx=4)
        ttk.Button(controls, text="Resume", command=self.resume_listening).pack(side="left", padx=4)
        ttk.Button(controls, text="Emergency stop", command=self.emergency_stop).pack(side="left", padx=4)
        tk.Label(
            controls_card,
            text="The microphone stays off until you press Start or enable listen-on-launch. Once active, say “Hey JARVIS”; follow-up commands stay open for the timeout below.",
            bg="#101a2d", fg="#8293ad", font=("Segoe UI", 9), justify="left", wraplength=470,
        ).pack(anchor="w", padx=18, pady=(8, 18))

        settings_card = self._card(self.voice_tab)
        settings_card.grid(row=1, column=1, sticky="nsew", padx=(10, 0), pady=(0, 12))
        tk.Label(settings_card, text="VOICE PREFERENCES", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 11)).pack(anchor="w", padx=18, pady=(18, 12))
        self._setting_row(settings_card, "Speech recognition language", self.language_var, ("auto", "en-IN", "en-US", "bn-BD"), self._language_changed)
        self._setting_row(settings_card, "Voice", self.gender_var, ("female", "male"), self._voice_changed)
        timeout_row = tk.Frame(settings_card, bg="#101a2d")
        timeout_row.pack(fill="x", padx=18, pady=8)
        tk.Label(timeout_row, text="Conversation idle timeout", bg="#101a2d", fg="#a8b8ce", font=("Segoe UI", 9)).pack(side="left")
        timeout_spin = ttk.Spinbox(timeout_row, from_=3, to=60, width=6, textvariable=self.timeout_var, command=self._save_voice_preferences)
        timeout_spin.pack(side="right")
        timeout_spin.bind("<FocusOut>", lambda _event: self._save_voice_preferences())
        self._setting_scale(settings_card, "Speech speed", self.rate_var, 0.6, 1.5)
        self._setting_scale(settings_card, "Speech volume", self.volume_var, 0.0, 1.0)
        ttk.Checkbutton(
            settings_card, text="Keep running in tray when I close the window",
            variable=self.keep_in_tray_var, command=self._save_background_setting,
        ).pack(anchor="w", padx=18, pady=(12, 4))
        ttk.Checkbutton(
            settings_card, text="Listen for Hey JARVIS when the app opens",
            variable=self.wake_on_launch_var, command=self._toggle_wake_on_launch,
        ).pack(anchor="w", padx=18, pady=(4, 4))

        info_card = self._card(self.voice_tab)
        info_card.grid(row=2, column=0, columnspan=2, sticky="ew", padx=0, pady=(4, 0))
        tk.Label(
            info_card,
            text="LANGUAGE REQUIREMENTS\nThe bundled Vosk wake-word model is English-only and works offline. Bengali or mixed-language commands need Google speech recognition (online, after wake) or another configured online provider. Bengali voice output uses Edge TTS (online) unless a Bengali Windows speech voice is installed. Online recognition and speech are separate opt-ins.",
            bg="#101a2d", fg="#a8b8ce", font=("Segoe UI", 9), justify="left", wraplength=1000,
        ).pack(anchor="w", padx=18, pady=16)

    def _build_pc_control(self) -> None:
        self._page_heading(self.pc_control_tab, "PC CONTROL", "Real actions run through JARVIS permissions and confirmation checks.")
        permission_card = self._card(self.pc_control_tab)
        permission_card.pack(fill="x", pady=(0, 12))
        ttk.Checkbutton(
            permission_card,
            text="Allow JARVIS to control applications, files, mouse and keyboard",
            variable=self.automation_var,
            command=self._toggle_automation,
        ).pack(anchor="w", padx=16, pady=14)
        shortcuts = self._card(self.pc_control_tab)
        shortcuts.pack(fill="x", pady=(0, 12))
        tk.Label(shortcuts, text="APPROVED QUICK ACTIONS", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 10)).pack(anchor="w", padx=15, pady=(13, 9))
        row = tk.Frame(shortcuts, bg="#101a2d")
        row.pack(fill="x", padx=10, pady=(0, 13))
        for label, command in (
            ("Open Chrome", "open chrome"),
            ("Open VS Code", "open vs code"),
            ("Open Notepad", "open notepad"),
            ("RAM report", "system status"),
            ("Screenshot", "take screenshot"),
        ):
            ttk.Button(row, text=label, command=lambda value=command: self._run_chat_command(value)).pack(side="left", padx=4)
        command_card = self._card(self.pc_control_tab)
        command_card.pack(fill="x", pady=(0, 12))
        tk.Label(command_card, text="COMMAND INPUT", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 10)).pack(anchor="w", padx=15, pady=(13, 6))
        command_row = tk.Frame(command_card, bg="#101a2d")
        command_row.pack(fill="x", padx=12, pady=(0, 12))
        self.pc_command_entry = ttk.Entry(command_row)
        self.pc_command_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.pc_command_entry.bind("<Return>", lambda _event: self._send_pc_command())
        ttk.Button(command_row, text="Run request", style="Accent.TButton", command=self._send_pc_command).pack(side="right")
        self.pc_control_result = tk.StringVar(value="Sensitive actions require a separate confirmation.")
        tk.Label(command_card, textvariable=self.pc_control_result, bg="#101a2d", fg="#93a8c4", font=("Segoe UI", 9), wraplength=850, justify="left").pack(anchor="w", padx=15, pady=(0, 12))
        warning = self._card(self.pc_control_tab)
        warning.pack(fill="x")
        tk.Label(
            warning,
            text="SAFETY BOUNDARY\nJARVIS does not execute arbitrary shell commands. Destructive or sensitive requests ask before acting. Emergency Stop pauses listening and interrupts speech output.",
            bg="#101a2d", fg="#a8b8ce", font=("Segoe UI", 9), justify="left", wraplength=850,
        ).pack(anchor="w", padx=15, pady=14)

    def _build_applications(self) -> None:
        self._page_heading(self.applications_tab, "APPLICATIONS", "Search apps detected from Start Menu shortcuts, installed paths, and app registrations.")
        search_card = self._card(self.applications_tab)
        search_card.pack(fill="x", pady=(0, 12))
        row = tk.Frame(search_card, bg="#101a2d")
        row.pack(fill="x", padx=12, pady=12)
        tk.Label(row, text="Find an application", bg="#101a2d", fg="#9eb0c8", font=("Segoe UI", 9)).pack(side="left", padx=(2, 10))
        self.app_search_var = tk.StringVar()
        self.app_search_entry = ttk.Entry(row, textvariable=self.app_search_var)
        self.app_search_entry.pack(side="left", fill="x", expand=True)
        self.app_search_entry.bind("<KeyRelease>", lambda _event: self._refresh_applications())
        ttk.Button(row, text="Open selected", style="Accent.TButton", command=self._open_selected_app).pack(side="left", padx=(8, 0))
        content = self._card(self.applications_tab)
        content.pack(fill="both", expand=True)
        self.applications_list = tk.Listbox(
            content, bg="#0b1424", fg="#d5e4f7", selectbackground="#1d416b",
            relief="flat", borderwidth=0, font=("Segoe UI", 10), activestyle="none",
        )
        self.applications_list.pack(fill="both", expand=True, padx=10, pady=10)
        self.applications_list.bind("<Double-Button-1>", lambda _event: self._open_selected_app())
        self.applications_count = tk.StringVar(value="")
        tk.Label(self.applications_tab, textvariable=self.applications_count, bg="#0a1020", fg="#8599b3", font=("Segoe UI", 8)).pack(anchor="w", pady=(8, 0))
        self._refresh_applications()

    def _build_file_manager(self) -> None:
        self._page_heading(self.file_manager_tab, "FILE MANAGER", "Search common folders, open a path, or create a folder in Documents.")
        search = self._card(self.file_manager_tab)
        search.pack(fill="x", pady=(0, 12))
        tk.Label(search, text="SEARCH DESKTOP · DOCUMENTS · DOWNLOADS", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=15, pady=(13, 7))
        row = tk.Frame(search, bg="#101a2d")
        row.pack(fill="x", padx=12, pady=(0, 12))
        self.file_search_entry = ttk.Entry(row)
        self.file_search_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.file_search_entry.bind("<Return>", lambda _event: self._search_file())
        ttk.Button(row, text="Find file", command=self._search_file).pack(side="left", padx=3)
        ttk.Button(row, text="Open result", style="Accent.TButton", command=self._open_file_result).pack(side="left", padx=3)
        self.file_result_var = tk.StringVar(value="Search results will show here.")
        tk.Label(search, textvariable=self.file_result_var, bg="#101a2d", fg="#91a5bf", font=("Segoe UI", 9), wraplength=860, justify="left").pack(anchor="w", padx=15, pady=(0, 13))
        create = self._card(self.file_manager_tab)
        create.pack(fill="x")
        tk.Label(create, text="CREATE A DOCUMENTS FOLDER", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=15, pady=(13, 7))
        create_row = tk.Frame(create, bg="#101a2d")
        create_row.pack(fill="x", padx=12, pady=(0, 12))
        self.folder_name_entry = ttk.Entry(create_row)
        self.folder_name_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.folder_name_entry.bind("<Return>", lambda _event: self._create_folder())
        ttk.Button(create_row, text="Create folder", command=self._create_folder).pack(side="right")
        tk.Label(
            self.file_manager_tab,
            text="PC control permission remains required for opening files and writing folders.",
            bg="#0a1020", fg="#7f93ae", font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(12, 0))

    def _build_system_monitor(self) -> None:
        self._page_heading(self.system_monitor_tab, "SYSTEM MONITOR", "Live measurements from Windows process and network counters.")
        summary = self._card(self.system_monitor_tab)
        summary.pack(fill="x", pady=(0, 12))
        tk.Label(summary, text="LIVE RESOURCE USAGE", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 10)).pack(anchor="w", padx=15, pady=(13, 8))
        summary_rows = tk.Frame(summary, bg="#101a2d")
        summary_rows.pack(fill="x", padx=15, pady=(0, 14))
        self.monitor_cpu = tk.StringVar(value="CPU  --")
        self.monitor_ram = tk.StringVar(value="RAM  --")
        self.monitor_disk = tk.StringVar(value="Storage  --")
        for variable in (self.monitor_cpu, self.monitor_ram, self.monitor_disk):
            tk.Label(summary_rows, textvariable=variable, bg="#101a2d", fg="#60cff8", font=("Segoe UI Semibold", 14)).pack(side="left", expand=True, padx=5)
        details = tk.Frame(self.system_monitor_tab, bg="#0a1020")
        details.pack(fill="both", expand=True)
        network = self._card(details)
        network.pack(side="left", fill="both", expand=True, padx=(0, 6))
        tk.Label(network, text="NETWORK STATUS", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 10)).pack(anchor="w", padx=14, pady=(13, 8))
        self.monitor_network = tk.StringVar(value="Checking interface addresses…")
        tk.Label(network, textvariable=self.monitor_network, bg="#101a2d", fg="#91a5bf", font=("Segoe UI", 9), wraplength=350, justify="left").pack(anchor="w", padx=14, pady=(0, 14))
        processes = self._card(details)
        processes.pack(side="left", fill="both", expand=True, padx=(6, 0))
        tk.Label(processes, text="RUNNING APPLICATIONS", bg="#101a2d", fg="#dfe9ff", font=("Segoe UI Semibold", 10)).pack(anchor="w", padx=14, pady=(13, 8))
        self.monitor_processes = tk.Listbox(processes, height=12, bg="#0b1424", fg="#a9bdd6", selectbackground="#1c3556", relief="flat", borderwidth=0, font=("Segoe UI", 9))
        self.monitor_processes.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    @staticmethod
    def _page_heading(parent: tk.Misc, title: str, subtitle: str) -> None:
        tk.Label(parent, text=title, bg="#0a1020", fg="#f2f6ff", font=("Segoe UI Semibold", 19)).pack(anchor="w")
        tk.Label(parent, text=subtitle, bg="#0a1020", fg="#8295af", font=("Segoe UI", 9), wraplength=850, justify="left").pack(anchor="w", pady=(29, 15))

    def _setting_row(
        self,
        parent: tk.Misc,
        title: str,
        variable: tk.StringVar,
        options: tuple[str, ...],
        callback: Callable[[], None],
    ) -> None:
        row = tk.Frame(parent, bg="#101a2d")
        row.pack(fill="x", padx=18, pady=7)
        tk.Label(row, text=title, bg="#101a2d", fg="#a8b8ce", font=("Segoe UI", 9)).pack(side="left")
        control = ttk.Combobox(row, textvariable=variable, values=options, state="readonly", width=16)
        control.pack(side="right")
        control.bind("<<ComboboxSelected>>", lambda _event: callback())

    def _setting_scale(self, parent: tk.Misc, title: str, variable: tk.DoubleVar, minimum: float, maximum: float) -> None:
        row = tk.Frame(parent, bg="#101a2d")
        row.pack(fill="x", padx=18, pady=5)
        tk.Label(row, text=title, bg="#101a2d", fg="#a8b8ce", font=("Segoe UI", 9)).pack(anchor="w")
        scale = ttk.Scale(row, variable=variable, from_=minimum, to=maximum, orient="horizontal")
        scale.pack(fill="x", pady=(3, 0))
        scale.bind("<ButtonRelease-1>", lambda _event: self._save_voice_preferences())

    def _build_settings(self) -> None:
        canvas = tk.Canvas(self.settings_tab, bg="#09111f", highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.settings_tab, orient="vertical", command=canvas.yview)
        content = ttk.Frame(canvas, padding=(0, 0, 12, 0))
        content.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=content, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        ttk.Label(content, text="Application Settings", style="Title.TLabel").pack(anchor="w", pady=(0, 12))
        ttk.Checkbutton(
            content, text="Start JARVIS when I sign in to Windows",
            variable=self.startup_var, command=self._toggle_startup,
        ).pack(anchor="w", pady=8)
        ttk.Checkbutton(
            content, text="Speak responses aloud",
            variable=self.speak_responses_var, command=self._save_speak_setting,
        ).pack(anchor="w", pady=8)
        ttk.Checkbutton(
            content,
            text="Allow online Edge TTS if offline voice output is unavailable",
            variable=self.online_tts_var,
            command=self._toggle_online_tts,
        ).pack(anchor="w", pady=8)
        ttk.Checkbutton(
            content,
            text="Allow PC control (mouse, keyboard, applications, and file operations)",
            variable=self.automation_var,
            command=self._toggle_automation,
        ).pack(anchor="w", pady=8)
        ttk.Label(content, text="Speech-to-text provider", style="Muted.TLabel").pack(anchor="w", pady=(18, 5))
        provider = ttk.Combobox(content, textvariable=self.provider_var, values=("vosk", "google"), state="readonly", width=25)
        provider.pack(anchor="w")
        provider.bind("<<ComboboxSelected>>", self._provider_changed)
        ttk.Label(
            content,
            text="Vosk is offline and English-only. Google speech recognition supports Bengali and English after the local English wake phrase, but sends command audio online. Mixed-language recognition is best-effort; choose Auto (English + Bangla) on the Voice page.",
            style="Muted.TLabel", wraplength=800,
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(content, text="Wake phrase", style="Muted.TLabel").pack(anchor="w", pady=(18, 5))
        phrase_row = ttk.Frame(content)
        phrase_row.pack(anchor="w")
        ttk.Entry(phrase_row, textvariable=self.wake_phrase_var, width=30).pack(side="left", padx=(0, 8))
        ttk.Button(phrase_row, text="Save phrase", command=self._save_wake_phrase).pack(side="left")
        ttk.Label(
            content,
            text="Cloud AI keys are stored in Windows Credential Manager, not in config.json or assistant memory.",
            style="Muted.TLabel", wraplength=800,
        ).pack(anchor="w", pady=(24, 0))
        ttk.Label(content, text="AI provider", style="Muted.TLabel").pack(anchor="w", pady=(22, 5))
        ai_provider = ttk.Combobox(
            content,
            textvariable=self.ai_provider_var,
            values=("ollama", "openai-compatible"),
            state="readonly",
            width=28,
        )
        ai_provider.pack(anchor="w")
        ai_provider.bind("<<ComboboxSelected>>", self._save_ai_provider)
        ttk.Label(content, text="AI model", style="Muted.TLabel").pack(anchor="w", pady=(12, 5))
        model_row = ttk.Frame(content)
        model_row.pack(anchor="w")
        ttk.Entry(model_row, textvariable=self.ai_model_var, width=38).pack(side="left", padx=(0, 8))
        ttk.Button(model_row, text="Save model", command=self._save_ai_model).pack(side="left")
        ttk.Label(content, text="OpenAI-compatible endpoint URL", style="Muted.TLabel").pack(anchor="w", pady=(12, 5))
        url_row = ttk.Frame(content)
        url_row.pack(anchor="w")
        ttk.Entry(url_row, textvariable=self.ai_url_var, width=58).pack(side="left", padx=(0, 8))
        ttk.Button(url_row, text="Save URL", command=self._save_ai_url).pack(side="left")
        ttk.Label(content, text="Cloud API key (stored in Windows Credential Manager)", style="Muted.TLabel").pack(anchor="w", pady=(12, 5))
        key_row = ttk.Frame(content)
        key_row.pack(anchor="w")
        self.api_key_entry = ttk.Entry(key_row, show="*", width=45)
        self.api_key_entry.pack(side="left", padx=(0, 8))
        ttk.Button(key_row, text="Save key", command=self._save_api_key).pack(side="left", padx=(0, 8))
        ttk.Button(key_row, text="Remove key", command=self._remove_api_key).pack(side="left")

    def _build_memory(self) -> None:
        ttk.Label(self.memory_tab, text="Saved Memory", style="Title.TLabel").pack(anchor="w", pady=(0, 10))
        self.memory_list = tk.Listbox(
            self.memory_tab, bg="#0d1726", fg="#e7eefb", selectbackground="#167b76",
            relief="flat", font=("Segoe UI", 10), height=18,
        )
        self.memory_list.pack(fill="both", expand=True, pady=(0, 10))
        add_row = ttk.Frame(self.memory_tab)
        add_row.pack(fill="x", pady=(0, 10))
        self.memory_key = ttk.Entry(add_row)
        self.memory_key.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.memory_key.insert(0, "Memory key")
        self.memory_value = ttk.Entry(add_row)
        self.memory_value.pack(side="left", fill="x", expand=True, padx=8)
        self.memory_value.insert(0, "Value")
        ttk.Button(add_row, text="Save", command=self._add_memory).pack(side="left", padx=(8, 0))
        buttons = ttk.Frame(self.memory_tab)
        buttons.pack(anchor="w")
        ttk.Button(buttons, text="Refresh", command=self._refresh_memory).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Delete selected", command=self._delete_selected_memory).pack(side="left", padx=8)
        ttk.Button(buttons, text="Clear all", command=self._clear_memory).pack(side="left", padx=8)
        self._refresh_memory()

    def _add_memory(self) -> None:
        key = self.memory_key.get().strip()
        value = self.memory_value.get().strip()
        if not key or key == "Memory key" or not value or value == "Value":
            messagebox.showerror("Memory not saved", "Enter both a key and a value.")
            return
        try:
            self.assistant.structured_memory.set(key, value)
        except ValueError as exc:
            messagebox.showerror("Memory not saved", str(exc))
            return
        self.memory_key.delete(0, "end")
        self.memory_value.delete(0, "end")
        self._refresh_memory()

    def _make_icon(self) -> Image.Image:
        image = Image.new("RGBA", (64, 64), "#09111f")
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((4, 4, 60, 60), radius=15, fill="#102238", outline="#23b5a8", width=3)
        draw.text((20, 10), "J", fill="#6fe5d6", stroke_width=1)
        return image

    def _send_chat(self) -> None:
        command = self.chat_entry.get().strip()
        if not command:
            return
        self.chat_entry.delete(0, "end")
        self._run_request(command)

    def _run_chat_command(self, command: str) -> None:
        self._show_page("AI Chat")
        self._run_request(command)

    def _append_chat(self, speaker: str, message: str) -> None:
        role = "user" if speaker == "You" else "assistant"
        for history in (getattr(self, "chat_history", None), getattr(self, "dashboard_transcript", None)):
            if history is None or not history.winfo_exists():
                continue
            history.configure(state="normal")
            history.insert("end", f"{speaker}\n", role)
            history.insert("end", f"{message}\n\n", "message")
            history.configure(state="disabled")
            history.see("end")

    def start_listening(self, consented: bool = False) -> None:
        if self._exiting:
            return
        if self._listener_thread and self._listener_thread.is_alive() and not self._pause_event.is_set():
            return
        if not consented and not self._permission_granted:
            provider = self.provider_var.get()
            details = (
                "JARVIS will keep the microphone open while waiting for the offline English wake phrase. "
                "Voice commands will use the selected recognition provider."
            )
            if provider == "google":
                details = (
                    "JARVIS will detect the wake phrase locally. After wake, command audio will be sent to Google Speech Recognition."
                )
            if not messagebox.askyesno("Enable microphone listening", details + "\n\nEnable listening now?"):
                return
            self._permission_granted = True
        self._pause_event.clear()
        self._set_assistant_state("Starting · verifying microphone")
        if not self._listener_thread or not self._listener_thread.is_alive():
            self._listener_thread = threading.Thread(target=self._listen_loop, name="JARVIS-Voice", daemon=True)
            self._listener_thread.start()

    def _listen_loop(self) -> None:
        try:
            if not self.assistant.speech.initialize_microphone():
                self._set_assistant_state("Microphone unavailable")
                self.root.after(0, lambda: messagebox.showerror(
                    "Microphone unavailable",
                    "No microphone could be opened. Check Windows microphone privacy permissions and the selected input device.",
                ))
                return
            while not self._stop_event.is_set():
                if self._pause_event.is_set():
                    self._set_assistant_state("Paused · microphone idle")
                    time.sleep(0.1)
                    continue
                self._set_assistant_state("Armed · microphone idle")
                try:
                    heard = self.assistant.speech.listen_for_wake_phrase()
                    if not heard or self._stop_event.is_set() or self._pause_event.is_set():
                        continue
                    self._set_assistant_state("Wake phrase recognized")
                    pending_command = self.assistant.speech.remove_wake_word(heard)
                    if not self.assistant.speech.speak("I'm listening."):
                        error = self.assistant.speech.last_voice_error or "No audio was produced."
                        self.root.after(0, lambda e=error: self._append_chat("Audio", e))
                    timeout = max(3, min(60, int(self.config.speech.get("conversation_timeout_seconds", 12))))
                    last_activity = time.monotonic()
                    while not self._stop_event.is_set() and not self._pause_event.is_set():
                        remaining = timeout - (time.monotonic() - last_activity)
                        if remaining <= 0:
                            break
                        if pending_command:
                            command = pending_command
                            pending_command = ""
                        else:
                            command = self.assistant.speech.listen_once(
                                timeout=max(1, min(2, int(remaining))),
                                phrase_time_limit=15,
                            )
                        if not command:
                            continue
                        command = self.assistant.speech.remove_wake_word(command)
                        if not command:
                            continue
                        last_activity = time.monotonic()
                        if command in {"end conversation", "goodbye", "that's all"}:
                            response = "Conversation ended. Say Hey JARVIS when you need me again."
                            self._set_assistant_state("Speaking")
                            spoken = self.assistant.speech.speak(response)
                            self.root.after(0, lambda r=response: self._append_chat("JARVIS", r))
                            if not spoken:
                                error = self.assistant.speech.last_voice_error or "No audio was produced."
                                self.root.after(0, lambda e=error: self._append_chat("Audio", e))
                            break
                        desktop_action = self.assistant.router._requires_desktop_permission(command.lower())
                        self._set_assistant_state(
                            "Executing · running approved desktop action"
                            if desktop_action else "Thinking · understanding request"
                        )
                        self.root.after(0, lambda c=command: self._append_chat("You", c))
                        response = self.assistant._handle_command(command, speak=False)
                        self.root.after(0, lambda c=command: self._add_activity(c))
                        self.root.after(0, lambda r=response: self._append_chat("JARVIS", r))
                        self._set_assistant_state("Speaking")
                        if not self.assistant.speech.speak(response):
                            error = self.assistant.speech.last_voice_error or "No audio was produced."
                            self.root.after(0, lambda e=error: self._append_chat("Audio", e))
                        if command in {"emergency stop", "stop all actions", "stop jarvis"}:
                            self._pause_event.set()
                            break
                    if not self._stop_event.is_set() and not self._pause_event.is_set():
                        self._set_assistant_state("Armed · microphone idle")
                except Exception as exc:
                    self._set_assistant_state("Voice error · listening paused")
                    self.root.after(0, lambda e=exc: messagebox.showerror("Voice assistant stopped", str(e)))
                    self._pause_event.set()
        finally:
            if not self._exiting and self._stop_event.is_set():
                self._set_assistant_state("Stopped · microphone off")

    def pause_listening(self) -> None:
        self._pause_event.set()
        self.assistant.speech.stop_speaking()
        self._set_assistant_state("Pausing · closing microphone capture")

    def resume_listening(self) -> None:
        self.assistant.off_mode = False
        self.start_listening(consented=self._permission_granted or self.wake_on_launch_var.get())

    def emergency_stop(self) -> None:
        self._pause_event.set()
        self.assistant.speech.stop_speaking()
        self.assistant.off_mode = True
        self.assistant.system.emergency_stop()
        self._set_assistant_state("Emergency stop · microphone paused")
        self._append_chat("JARVIS", "Emergency stop activated. Microphone listening is paused.")

    def _set_assistant_state(self, state: str) -> None:
        if self._exiting:
            return
        def update() -> None:
            if not self._exiting and self.root.winfo_exists():
                self.status_var.set(state)
                microphone_status = self.assistant.speech.microphone_status
                if microphone_status == "Capturing":
                    label = "MICROPHONE CAPTURING"
                elif microphone_status == "Unavailable":
                    label = "MICROPHONE UNAVAILABLE"
                elif not self._pause_event.is_set():
                    label = "MICROPHONE ARMED"
                else:
                    label = "MICROPHONE OFF"
                self.microphone_var.set(label)
                normalized = state.lower()
                if microphone_status == "Capturing":
                    mode = "LISTENING"
                elif normalized.startswith("speaking"):
                    mode = "SPEAKING"
                elif normalized.startswith("thinking"):
                    mode = "THINKING"
                elif normalized.startswith("executing"):
                    mode = "EXECUTING"
                elif any(token in normalized for token in ("error", "unavailable", "failed")):
                    mode = "ERROR"
                else:
                    mode = "IDLE"
                self._ui_mode = mode
                palette = HolographicVisualizer.PALETTE[mode]
                self.visualizer_canvas.set_state(mode)
                if hasattr(self, "action_state"):
                    self.action_state.configure(text=mode, fg=palette[0])
        self.root.after(0, update)

    def _speech_status_callback(self, state: str) -> None:
        if state == "Capturing":
            self._set_assistant_state("Listening · microphone open")
        elif state == "Speaking":
            self._set_assistant_state("Speaking")
        elif state == "Recognition unavailable":
            self._set_assistant_state("Recognition unavailable · check network")
        elif state == "Output unavailable":
            error = self.assistant.speech.last_voice_error or "Check voice settings."
            self._set_assistant_state(f"Speech output unavailable · {error}")
        elif state == "Ready":
            self._set_assistant_state(
                "Paused · microphone idle" if self._pause_event.is_set()
                else "Armed · microphone idle"
            )

    def _add_activity(self, command: str) -> None:
        stamp = datetime.datetime.now().strftime("%I:%M %p")
        entry = f"{stamp}  {command[:34]}"
        self._activity_entries.insert(0, entry)
        del self._activity_entries[10:]
        if hasattr(self, "action_log") and self.action_log.winfo_exists():
            self.action_log.delete(0, "end")
            for activity in self._activity_entries:
                self.action_log.insert("end", activity)
            self.action_log.see("end")

    def _refresh_system_status(self) -> None:
        cpu = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()
        self.cpu_var.set(f"CPU  {cpu:.0f}%")
        self.ram_var.set(f"RAM  {memory.percent:.0f}%")
        try:
            disk = psutil.disk_usage(Path.home().anchor)
            self.disk_var.set(f"Disk  {disk.percent:.0f}%")
        except OSError:
            disk = None
            self.disk_var.set("Disk  unavailable")
        if hasattr(self, "metric_values"):
            values = {"cpu": cpu, "ram": memory.percent, "disk": disk.percent if disk else 0}
            for key, value in values.items():
                self.metric_values[key].set(f"{value:.0f}%")
                self.metric_bars[key]["value"] = value
        self._refresh_network_status()
        self._refresh_active_apps()
        self._refresh_clock()
        if self._active_page == "System Monitor":
            self._refresh_system_monitor(cpu, memory.percent, disk.percent if disk else 0)
        if not self._exiting:
            self.root.after(1800, self._refresh_system_status)

    def _refresh_network_status(self) -> None:
        try:
            interfaces = psutil.net_if_stats()
            connected = [
                (name, address.address)
                for name, addresses in psutil.net_if_addrs().items()
                if name in interfaces and interfaces[name].isup
                for address in addresses
                if address.family == socket.AF_INET and address.address and not address.address.startswith("127.")
            ]
        except (psutil.Error, OSError) as exc:
            self.network_var.set(f"Network status unavailable · {exc}")
            self.connection_var.set("NETWORK UNKNOWN")
            self.online_dot.configure(fg="#ff9d59")
            return
        if connected:
            name, address = connected[0]
            self.network_var.set(f"Network connected · {name}\n{address}")
            self.connection_var.set("NETWORK CONNECTED")
            self.online_dot.configure(fg="#31d995")
        else:
            self.network_var.set("Network offline · no active IPv4 address")
            self.connection_var.set("NETWORK OFFLINE")
            self.online_dot.configure(fg="#ff9d59")
        if self._active_page == "System Monitor":
            self.monitor_network.set(self.network_var.get())

    def _refresh_active_apps(self) -> None:
        names: list[str] = []
        excluded = {
            "system", "registry", "svchost.exe", "conhost.exe", "dwm.exe",
            "searchhost.exe", "runtimebroker.exe", "sihost.exe",
        }
        try:
            for process in psutil.process_iter(["name"]):
                name = (process.info.get("name") or "").strip()
                lowered = name.lower()
                if name and lowered not in excluded and name not in names:
                    names.append(name)
                if len(names) >= 5:
                    break
        except (psutil.Error, OSError):
            names = []
        if hasattr(self, "active_apps_list"):
            self.active_apps_list.delete(0, "end")
            for name in names:
                self.active_apps_list.insert("end", f"●  {name}")
            if not names:
                self.active_apps_list.insert("end", "No process data available")
        if hasattr(self, "monitor_processes") and self._active_page == "System Monitor":
            self.monitor_processes.delete(0, "end")
            for name in names:
                self.monitor_processes.insert("end", name)

    def _refresh_clock(self) -> None:
        now = datetime.datetime.now()
        self.clock_var.set(now.strftime("%a, %d %b  ·  %I:%M %p"))

    def _refresh_system_monitor(self, cpu: float | None = None, ram: float | None = None, disk: float | None = None) -> None:
        cpu_value = psutil.cpu_percent(interval=None) if cpu is None else cpu
        ram_value = psutil.virtual_memory().percent if ram is None else ram
        disk_available = True
        if disk is None:
            try:
                disk_value = psutil.disk_usage(Path.home().anchor).percent
            except OSError:
                disk_value = 0
                disk_available = False
        else:
            disk_value = disk
        self.monitor_cpu.set(f"CPU   {cpu_value:.0f}%")
        self.monitor_ram.set(f"RAM   {ram_value:.0f}%")
        self.monitor_disk.set(f"Storage   {disk_value:.0f}%" if disk_available else "Storage   unavailable")
        self.monitor_network.set(self.network_var.get())
        self._refresh_active_apps()

    def _refresh_provider_status(self) -> None:
        if not self.config.ai.get("use_local_llm", True):
            provider = "Knowledge base · local"
        elif self.ai_provider_var.get() == "openai-compatible":
            provider = "OpenAI-compatible · configured endpoint"
        else:
            provider = f"{self.ai_provider_var.get().title()} · {self.ai_model_var.get()}"
        self.provider_status_var.set(provider)

    def _refresh_applications(self) -> None:
        if not hasattr(self, "applications_list"):
            return
        query = self.app_search_var.get().strip().lower()
        apps = sorted(self.assistant.system.app_index)
        matches = [name for name in apps if query in name] if query else apps
        self.applications_list.delete(0, "end")
        for name in matches[:250]:
            self.applications_list.insert("end", name)
        self.applications_count.set(f"{len(matches)} applications" + (f" matching “{query}”" if query else " detected"))

    def _open_selected_app(self) -> None:
        selection = self.applications_list.curselection()
        if not selection:
            messagebox.showinfo("Select an application", "Choose an application from the detected apps list.")
            return
        app_name = self.applications_list.get(selection[0])
        self._run_chat_command(f"open {app_name}")

    def _search_file(self) -> None:
        query = self.file_search_entry.get().strip()
        if not query:
            self.file_result_var.set("Enter a name or full path to search.")
            return
        self.file_result_var.set(f"Searching for “{query}”…")
        def find() -> None:
            try:
                path = self.assistant.system.find_file(query)
                result = str(path) if path else f"No matching file found for “{query}”."
            except OSError as exc:
                result = f"File search failed: {exc}"
            self.root.after(0, lambda value=result: self.file_result_var.set(value))
        threading.Thread(target=find, name="JARVIS-FileSearch", daemon=True).start()

    def _open_file_result(self) -> None:
        result = self.file_result_var.get()
        if not result or result.startswith(("No matching", "Search results", "Enter a name", "Searching", "File search failed")):
            self._search_file()
            return
        self._run_chat_command(f"open {result}")

    def _create_folder(self) -> None:
        name = self.folder_name_entry.get().strip()
        if not name:
            messagebox.showerror("Folder not created", "Enter a folder name.")
            return
        self._run_request(
            f"create folder {name}",
            on_response=lambda response: self.file_result_var.set(response),
        )

    def _send_pc_command(self) -> None:
        command = self.pc_command_entry.get().strip()
        if not command:
            return
        self.pc_command_entry.delete(0, "end")
        self._run_request(command, on_response=lambda response: self.pc_control_result.set(response))

    def _send_dashboard_message(self) -> None:
        command = self.dashboard_entry.get().strip()
        if not command:
            return
        self.dashboard_entry.delete(0, "end")
        self._run_request(command)

    def _run_request(self, command: str, on_response: Callable[[str], None] | None = None) -> None:
        self._append_chat("You", command)
        desktop_action = self.assistant.router._requires_desktop_permission(command.lower())
        self._set_assistant_state("Executing · running approved desktop action" if desktop_action else "Thinking · processing request")

        def execute() -> None:
            try:
                response = self.assistant._handle_command(command, speak=False)
            except Exception as exc:
                response = f"JARVIS could not complete that request: {exc}"
                self._set_assistant_state("Voice error · request failed")
            else:
                self._set_assistant_state("Idle · request complete")
            self.root.after(0, lambda value=response: self._append_chat("JARVIS", value))
            self.root.after(0, lambda value=command: self._add_activity(value))
            if on_response:
                self.root.after(0, lambda value=response: on_response(value))
            if self.speak_responses_var.get():
                if not self.assistant.speech.speak(response):
                    error = self.assistant.speech.last_voice_error or "No audio was produced."
                    self.root.after(0, lambda value=error: self._append_chat("Audio", value))
        threading.Thread(target=execute, name="JARVIS-Request", daemon=True).start()

    def _request_confirmation(self, action: str) -> str | None:
        result: list[str | None] = [None]
        completed = threading.Event()

        def ask() -> None:
            result[0] = "yes" if messagebox.askyesno(
                "JARVIS action approval",
                f"Action requested:\n\n{action}\n\nAllow JARVIS to continue?",
                icon="warning",
            ) else None
            completed.set()

        self.root.after(0, ask)
        if not completed.wait(timeout=180):
            return None
        return result[0]

    def _save_option(self, key: str, value: object) -> None:
        self.config.speech[key] = value
        try:
            save_config(self.config)
        except OSError as exc:
            messagebox.showerror("Settings not saved", f"Could not save this setting: {exc}")

    def _save_background_setting(self) -> None:
        self._save_option("background_enabled", self.keep_in_tray_var.get())

    def _save_speak_setting(self) -> None:
        self._save_option("speak_responses", self.speak_responses_var.get())

    def _toggle_online_tts(self) -> None:
        enabled = self.online_tts_var.get()
        if enabled and not messagebox.askyesno(
            "Allow online speech",
            "If offline text-to-speech is unavailable, JARVIS may send response text to Microsoft Edge TTS. Enable this fallback?",
        ):
            self.online_tts_var.set(False)
            return
        self._save_option("allow_online_tts", enabled)

    def _toggle_automation(self) -> None:
        enabled = self.automation_var.get()
        if enabled and not messagebox.askyesno(
            "Enable PC control",
            "This permits JARVIS to control the mouse, keyboard, applications, and files when you request those actions. "
            "Destructive and system actions still require separate confirmation. Enable PC control?",
        ):
            self.automation_var.set(False)
            return
        self.config.safety["automation_enabled"] = enabled
        try:
            save_config(self.config)
        except OSError as exc:
            self.automation_var.set(not enabled)
            self.config.safety["automation_enabled"] = not enabled
            messagebox.showerror("Settings not saved", f"Could not save this setting: {exc}")

    def _toggle_startup(self) -> None:
        enabled = self.startup_var.get()
        previous = not enabled
        try:
            set_startup_enabled(enabled)
            self.config.speech["start_with_windows"] = enabled
            save_config(self.config)
        except OSError as exc:
            self.startup_var.set(previous)
            self.config.speech["start_with_windows"] = previous
            try:
                set_startup_enabled(previous)
            except OSError as rollback_exc:
                messagebox.showerror(
                    "Startup setting failed",
                    f"Could not update startup settings: {exc}\nCould not restore the previous registry value: {rollback_exc}",
                )
            else:
                messagebox.showerror("Startup setting failed", str(exc))

    def _toggle_wake_on_launch(self) -> None:
        enabled = self.wake_on_launch_var.get()
        if enabled and not self._permission_granted:
            if not messagebox.askyesno(
                "Allow wake-word listening at launch",
                "This permits JARVIS to use the microphone for offline Hey JARVIS detection whenever the app launches. "
                "Windows startup remains a separate setting. Enable this?",
            ):
                self.wake_on_launch_var.set(False)
                return
            self._permission_granted = True
        self._save_option("wake_enabled", enabled)
        if enabled:
            self.start_listening(consented=True)
        else:
            self.pause_listening()

    def _provider_changed(self, _event: object = None) -> None:
        provider = self.provider_var.get()
        if provider == "google" and not messagebox.askyesno(
            "Allow online speech recognition",
            "After the local Hey JARVIS wake phrase, command audio is sent to Google Speech Recognition. "
            "This is required for Bengali and mixed-language speech. Enable this online provider?",
        ):
            previous = self.config.speech.get("recognition_provider", "vosk")
            self.provider_var.set(previous)
            return
        self._save_option("recognition_provider", provider)

    def _language_changed(self) -> None:
        language = self.language_var.get()
        if language in {"auto", "bn-BD"} and self.provider_var.get() != "google":
            if not messagebox.askyesno(
                "Enable Bengali recognition",
                "Bengali and English+Bengali speech require online Google recognition; command audio is sent to Google after wake. Enable it?",
            ):
                self.language_var.set(self.config.speech.get("recognition_language", "en-IN"))
                return
            self.provider_var.set("google")
            self._save_option("recognition_provider", "google")
        self._save_option("recognition_language", language)

    def _voice_changed(self) -> None:
        self._save_voice_preferences()

    def _save_voice_preferences(self) -> None:
        try:
            timeout = max(3, min(60, int(self.timeout_var.get())))
            rate = max(0.6, min(1.5, float(self.rate_var.get())))
            volume = max(0.0, min(1.0, float(self.volume_var.get())))
        except (ValueError, tk.TclError):
            messagebox.showerror("Voice settings not saved", "Enter a valid timeout, speed, and volume.")
            return
        self.timeout_var.set(timeout)
        self.rate_var.set(rate)
        self.volume_var.set(volume)
        self.config.speech["conversation_timeout_seconds"] = timeout
        self.config.speech["speech_rate"] = rate
        self.config.speech["speech_volume"] = volume
        self.config.speech["voice_gender"] = self.gender_var.get()
        try:
            save_config(self.config)
        except OSError as exc:
            messagebox.showerror("Voice settings not saved", str(exc))

    def _save_ai_provider(self, _event: object = None) -> None:
        self.config.ai["local_provider"] = self.ai_provider_var.get()
        self._save_ai_config()
        self._refresh_provider_status()

    def _save_ai_model(self) -> None:
        model = self.ai_model_var.get().strip()
        if not model:
            messagebox.showerror("Model not saved", "Enter a model name.")
            return
        self.config.ai["local_model"] = model
        self._save_ai_config()
        self._refresh_provider_status()

    def _save_ai_url(self) -> None:
        url = self.ai_url_var.get().strip()
        if url and not url.startswith(("https://", "http://")):
            messagebox.showerror("URL not saved", "Enter a valid http:// or https:// endpoint.")
            return
        self.config.ai["openai_compatible_url"] = url
        self._save_ai_config()
        self._refresh_provider_status()

    def _save_ai_config(self) -> None:
        try:
            save_config(self.config)
        except OSError as exc:
            messagebox.showerror("Settings not saved", str(exc))

    def _save_api_key(self) -> None:
        value = self.api_key_entry.get().strip()
        if not value:
            messagebox.showerror("Key not saved", "Enter an API key.")
            return
        try:
            save_api_key(value)
        except Exception as exc:
            messagebox.showerror(
                "Credential storage unavailable",
                f"Could not save the key to Windows Credential Manager: {exc}",
            )
            return
        self.api_key_entry.delete(0, "end")
        messagebox.showinfo("API key saved", "The API key is stored in Windows Credential Manager, not in config.json.")

    def _remove_api_key(self) -> None:
        try:
            delete_api_key()
            messagebox.showinfo("API key removed", "The saved cloud API key was removed.")
        except Exception as exc:
            messagebox.showerror("API key removal failed", str(exc))

    def _save_wake_phrase(self) -> None:
        phrase = self.wake_phrase_var.get().strip().lower()
        if not phrase or len(phrase.split()) > 4:
            messagebox.showerror("Invalid wake phrase", "Enter a phrase of one to four words.")
            return
        self.wake_phrase_var.set(phrase)
        self._save_option("wake_phrase", phrase)

    def _refresh_memory(self) -> None:
        self.memory_list.delete(0, "end")
        for key, entry in self.assistant.structured_memory.list_entries().items():
            self.memory_list.insert("end", f"{key}: {entry.get('value', '')}")

    def _delete_selected_memory(self) -> None:
        selection = self.memory_list.curselection()
        if not selection:
            return
        key = self.memory_list.get(selection[0]).split(":", 1)[0]
        if self.assistant.structured_memory.delete(key):
            self._refresh_memory()

    def _clear_memory(self) -> None:
        if messagebox.askyesno("Clear memory", "Permanently delete all saved JARVIS memory?"):
            self.assistant.structured_memory.clear()
            self._refresh_memory()

    def _tray_show(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        self.root.after(0, self._show_window)

    def _tray_start(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        self.root.after(0, self.start_listening)

    def _tray_pause(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        self.root.after(0, self.pause_listening)

    def _tray_resume(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        self.root.after(0, self.resume_listening)

    def _tray_emergency(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        self.root.after(0, self.emergency_stop)

    def _tray_exit(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        self.root.after(0, self._exit)

    def _show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _on_close(self) -> None:
        if self.keep_in_tray_var.get():
            self.root.withdraw()
            return
        if messagebox.askyesno("Exit JARVIS", "Exit JARVIS and stop microphone listening?"):
            self._exit()

    def _exit(self) -> None:
        if self._exiting:
            return
        self._exiting = True
        self._stop_event.set()
        self._pause_event.set()
        self.assistant.speech.set_status_callback(None)
        self.assistant.speech.stop_speaking()
        try:
            self._tray.stop()
        finally:
            self._finish_shutdown()

    def _poll_installer_shutdown(self) -> None:
        if self._exiting:
            return
        if self._installer_shutdown_signal.shutdown_requested():
            self._exit()
            return
        self.root.after(200, self._poll_installer_shutdown)

    def _finish_shutdown(self) -> None:
        if self._listener_thread and self._listener_thread.is_alive():
            self.root.after(100, self._finish_shutdown)
            return
        self.assistant.speech.close()
        self._installer_shutdown_signal.close()
        self.root.destroy()


def run_desktop(config: JarvisConfig, start_hidden: bool = False) -> None:
    JarvisDesktopApp(config, start_hidden=start_hidden).run()
