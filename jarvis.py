import base64
import ctypes
import io
import json
import math
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

import pyautogui
from PIL import ImageGrab

pyautogui.FAILSAFE = True  # Slam cursor to top-left corner to stop immediately

GITHUB_REPO = "LightningBlade/Jarvis"
APP_VERSION = "1.0.1"

BLOCKED_KEYWORDS = [
    "steam", "epicgames", "riot", "battlenet", "ubisoft", "ea desktop",
    "roblox", "minecraft", "valorant", "genshin", "fortnite", "gta",
    "counter-strike", "dota", "league of legends", "gog galaxy", "playnite"
]

CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Jarvis"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_FILE = CONFIG_DIR / "allowed_apps.json"


def is_game_app(name: str, exe_path: str = "") -> bool:
    haystack = f"{name} {exe_path}".lower()
    return any(k in haystack for k in BLOCKED_KEYWORDS)


def get_battery_info():
    try:
        class SYSTEM_POWER_STATUS(ctypes.Structure):
            _fields_ = [
                ("ACLineStatus", ctypes.c_byte),
                ("BatteryFlag", ctypes.c_byte),
                ("BatteryLifePercent", ctypes.c_byte),
                ("SystemStatusFlag", ctypes.c_byte),
                ("BatteryLifeTime", ctypes.c_ulong),
                ("BatteryFullLifeTime", ctypes.c_ulong),
            ]
        status = SYSTEM_POWER_STATUS()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
            pct = status.BatteryLifePercent
            ac = status.ACLineStatus == 1
            if pct <= 100:
                return pct, ("CHARGING / AC CONNECTED" if ac else "ON BATTERY POWER")
    except Exception:
        pass
    return 100, "AC / DESKTOP POWER"


class JarvisApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("JARVIS // OS-1 VISUAL AGENT")
        self.geometry("1160x700")
        self.configure(bg="#060d18")
        self.resizable(True, True)

        self.allowed_apps = self._load_allowed()
        self.blocked_count = 0
        self.chat_visible = False
        self.recording = False
        self.angle = 0

        self._build_ui()
        self.bind("<KeyPress>", self._on_global_key)
        self._animate_core()
        self._refresh_battery()
        self.log(f"JARVIS v{APP_VERSION} online. Press 'C' to toggle hidden chat bar.")

    def _load_allowed(self):
        if ALLOWED_FILE.exists():
            try:
                return json.loads(ALLOWED_FILE.read_text(encoding="utf-8"))
            except Exception:
                return []
        return []

    def _build_ui(self):
        bg = "#060d18"
        panel_bg = "#0b1728"
        cyan = "#00e5ff"
        amber = "#ffaa00"
        green = "#2ef29d"

        # Top Header
        header = tk.Frame(self, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, height=54)
        header.pack(fill="x", padx=12, pady=(10, 6))
        header.pack_propagate(False)

        tk.Label(header, text="JARVIS", fg=cyan, bg=panel_bg, font=("Segoe UI", 18, "bold")).pack(side="left", padx=(14, 6))
        tk.Label(header, text="// OS-1 VISUAL AGENT", fg="#8ecae6", bg=panel_bg, font=("Segoe UI", 10, "bold")).pack(side="left")

        tk.Button(header, text="UPDATE", bg="#102842", fg=cyan, bd=0, padx=10, pady=4,
                  command=self.check_github_update).pack(side="right", padx=8)
        tk.Button(header, text="SCAN APPS", bg="#102842", fg=green, bd=0, padx=10, pady=4,
                  command=self.open_app_scanner).pack(side="right", padx=4)
        tk.Label(header, text=f"v{APP_VERSION}  |  CLOUD: GROQ-VISION", fg="#7bdff2", bg=panel_bg,
                 font=("Consolas", 9)).pack(side="right", padx=12)

        # Main 3-Column Body
        body = tk.Frame(self, bg=bg)
        body.pack(fill="both", expand=True, padx=12, pady=4)
        body.grid_columnconfigure(0, weight=1, minsize=290)
        body.grid_columnconfigure(1, weight=2, minsize=460)
        body.grid_columnconfigure(2, weight=1, minsize=290)
        body.grid_rowconfigure(0, weight=1)

        # LEFT COLUMN
        left = tk.Frame(body, bg=bg)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        # Battery Power Card
        bat_card = tk.Frame(left, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, padx=10, pady=8)
        bat_card.pack(fill="x", pady=(0, 8))
        tk.Label(bat_card, text="CONTROL & SYSTEM STATUS", fg=cyan, bg=panel_bg, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.bat_pct_lbl = tk.Label(bat_card, text="98% POWER", fg="#ffffff", bg=panel_bg, font=("Segoe UI", 15, "bold"))
        self.bat_pct_lbl.pack(anchor="w", pady=(4, 0))
        self.bat_status_lbl = tk.Label(bat_card, text="STATUS: CHECKING...", fg=green, bg=panel_bg, font=("Consolas", 8))
        self.bat_status_lbl.pack(anchor="w")
        self.bat_bar = tk.Canvas(bat_card, height=12, bg="#050b14", highlightthickness=1, highlightbackground="#1c567a")
        self.bat_bar.pack(fill="x", pady=(6, 2))

        # Screen & Macro Recorder Card
        rec_card = tk.Frame(left, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, padx=10, pady=8)
        rec_card.pack(fill="x", pady=(0, 8))
        tk.Label(rec_card, text="SCREEN & MACRO RECORDER", fg=cyan, bg=panel_bg, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.rec_state_lbl = tk.Label(rec_card, text="STATUS: STANDBY / IDLE", fg=amber, bg=panel_bg, font=("Consolas", 8))
        self.rec_state_lbl.pack(anchor="w", pady=(2, 6))
        rec_btns = tk.Frame(rec_card, bg=panel_bg)
        rec_btns.pack(fill="x")
        tk.Button(rec_btns, text="● REC", bg="#4a121b", fg="#ff6b7a", bd=0, padx=10, pady=4,
                  command=self._start_rec).pack(side="left", expand=True, fill="x", padx=(0, 4))
        tk.Button(rec_btns, text="■ STOP", bg="#132942", fg="#dceeff", bd=0, padx=10, pady=4,
                  command=self._stop_rec).pack(side="left", expand=True, fill="x", padx=2)
        tk.Button(rec_btns, text="SAVE", bg="#132942", fg=cyan, bd=0, padx=10, pady=4,
                  command=self._save_rec).pack(side="left", expand=True, fill="x", padx=(4, 0))

        # Active Connections & App Guard Card
        conn_card = tk.Frame(left, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, padx=10, pady=8)
        conn_card.pack(fill="both", expand=True)
        tk.Label(conn_card, text="ACTIVE CONNECTIONS & APP GUARD", fg=cyan, bg=panel_bg, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 6))

        self.apps_lbl = tk.Label(conn_card, text=f"ALL PC APPS: {len(self.allowed_apps)} AUTHORIZED", fg=green, bg=panel_bg, font=("Consolas", 8))
        self.apps_lbl.pack(anchor="w", pady=2)
        self.games_lbl = tk.Label(conn_card, text="GAME GUARD: ACTIVE (ALL GAMES BLOCKED)", fg=amber, bg=panel_bg, font=("Consolas", 8))
        self.games_lbl.pack(anchor="w", pady=2)
        for line in [
            "GITHUB REPO: LightningBlade/Jarvis",
            "ARDUINO IDE: GUI & CLI READY",
            "OS CURSOR: ATTACHED (PyAutoGUI)",
            "FAILSAFE: TOP-LEFT CORNER SLAM"
        ]:
            tk.Label(conn_card, text=line, fg="#9ad4eb", bg=panel_bg, font=("Consolas", 8)).pack(anchor="w", pady=2)

        # CENTER COLUMN (Arc Reactor HUD + Hidden Lower-Center Chat Bar)
        center = tk.Frame(body, bg=bg)
        center.grid(row=0, column=1, sticky="nsew", padx=4)

        self.hud_canvas = tk.Canvas(center, bg=bg, highlightthickness=0)
        self.hud_canvas.pack(fill="both", expand=True)

        # Hidden Chat Bar placed in lower-center area (toggled by pressing 'C')
        self.chat_frame = tk.Frame(center, bg="#08182b", highlightbackground=cyan, highlightthickness=1, padx=8, pady=6)
        chat_top = tk.Frame(self.chat_frame, bg="#08182b")
        chat_top.pack(fill="x")
        tk.Label(chat_top, text="JARVIS CORE // [PRESS 'C' TO HIDE]", fg=cyan, bg="#08182b", font=("Consolas", 8, "bold")).pack(side="left")
        tk.Label(chat_top, text="[ENTER TO SEND]", fg="#7bdff2", bg="#08182b", font=("Consolas", 8)).pack(side="right")

        chat_row = tk.Frame(self.chat_frame, bg="#08182b")
        chat_row.pack(fill="x", pady=(4, 0))
        self.chat_entry = tk.Entry(chat_row, bg="#040c17", fg="#ffffff", insertbackground=cyan,
                                   bd=1, relief="solid", font=("Segoe UI", 10))
        self.chat_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.chat_entry.bind("<Return>", lambda _e: self._submit_chat())
        self.chat_entry.bind("<Escape>", lambda _e: self.toggle_chat(False))
        tk.Button(chat_row, text="SEND", bg="#0088b8", fg="#ffffff", bd=0, padx=12, pady=4,
                  font=("Segoe UI", 9, "bold"), command=self._submit_chat).pack(side="left", padx=(6, 0))

        # RIGHT COLUMN
        right = tk.Frame(body, bg=bg)
        right.grid(row=0, column=2, sticky="nsew", padx=(6, 0))

        dir_card = tk.Frame(right, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, padx=10, pady=8)
        dir_card.pack(fill="x", pady=(0, 8))
        tk.Label(dir_card, text="DIRECTIVE INPUT", fg=cyan, bg=panel_bg, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.dir_text = tk.Text(dir_card, height=5, bg="#050c17", fg="#e6f7ff", insertbackground=cyan,
                                bd=1, relief="solid", font=("Segoe UI", 9), wrap="word")
        self.dir_text.pack(fill="x", pady=(6, 6))
        tk.Button(dir_card, text="EXECUTE DIRECTIVE", bg="#0088b8", fg="#ffffff", bd=0, pady=6,
                  font=("Segoe UI", 9, "bold"), command=self._submit_directive_box).pack(fill="x")

        macro_card = tk.Frame(right, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, padx=10, pady=8)
        macro_card.pack(fill="both", expand=True)
        tk.Label(macro_card, text="QUICK MACROS / SHORTCUTS", fg=cyan, bg=panel_bg, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 6))

        macros = [
            ("⚡ OPEN ARDUINO IDE & SELECT UNO", "Open Arduino IDE, click Tools, select Board, and choose Arduino Uno"),
            ("📂 OPEN GITHUB REPO IN BROWSER", "Open browser and navigate to github.com/LightningBlade/Jarvis"),
            ("🔌 SCAN ARDUINO SERIAL PORTS", "Open Arduino IDE and check Tools > Port for connected boards
