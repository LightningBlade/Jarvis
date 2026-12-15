import base64
import ctypes
import io
import json
import math
import os
import subprocess
import sys
import threading
import time
import urllib.request
import winreg
from pathlib import Path
import tkinter as tk

import pyautogui
from PIL import Image, ImageDraw, ImageGrab, ImageTk

pyautogui.FAILSAFE = True  # Slam cursor to top-left corner to stop immediately

GITHUB_REPO = "LightningBlade/Jarvis"
APP_VERSION = "1.0.4"

BLOCKED_KEYWORDS = [
    "steam", "epicgames", "riot", "battlenet", "ubisoft", "ea desktop",
    "roblox", "minecraft", "valorant", "genshin", "fortnite", "gta",
    "counter-strike", "dota", "league of legends", "gog galaxy", "playnite"
]

CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Jarvis"
CONFIG_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_FILE = CONFIG_DIR / "allowed_apps.json"


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def is_game_app(name: str, exe_path: str = "") -> bool:
    haystack = f"{name} {exe_path}".lower()
    return any(k in haystack for k in BLOCKED_KEYWORDS)


def get_groq_api_key() -> str:
    env_val = os.environ.get("GROQ_API_KEY", "").strip()
    if env_val:
        return env_val
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Environment") as key:
            reg_val, _ = winreg.QueryValueEx(key, "GROQ_API_KEY")
            if isinstance(reg_val, str) and reg_val.strip():
                os.environ["GROQ_API_KEY"] = reg_val.strip()
                return reg_val.strip()
    except OSError:
        pass
    return ""


def find_iscc_exe():
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Inno Setup 6" / "ISCC.exe",
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return "ISCC.exe"


def create_fallback_logo_image(size: int = 64) -> Image.Image:
    img = Image.new("RGBA", (size, size), (6, 13, 24, 255))
    draw = ImageDraw.Draw(img)
    s = size / 38.0
    shield = [
        (19 * s, 3 * s), (34 * s, 10 * s), (30 * s, 27 * s),
        (19 * s, 36 * s), (8 * s, 27 * s), (4 * s, 10 * s)
    ]
    draw.polygon(shield, fill=(8, 27, 46, 255), outline=(0, 229, 255, 255))
    draw.ellipse((11 * s, 11 * s, 27 * s, 27 * s), outline=(0, 229, 255, 255))
    cursor = [
        (15 * s, 13 * s), (25 * s, 20 * s), (20 * s, 21 * s),
        (22 * s, 27 * s), (19 * s, 28 * s), (17 * s, 22 * s), (14 * s, 24 * s)
    ]
    draw.polygon(cursor, fill=(0, 229, 255, 255), outline=(255, 255, 255, 255))
    return img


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
        self.title("JARVIS")
        self.geometry("1160x700")
        self.configure(bg="#060d18")
        self.resizable(True, True)

        self.allowed_apps = self._load_allowed()
        self.blocked_count = 0
        self.chat_visible = False
        self.recording = False
        self.angle = 0
        self.custom_logo_photo = None
        self.taskbar_icon_photo = None

        self._apply_window_icon()
        self._build_ui()
        self.bind_all("<KeyPress>", self._on_global_key)
        self._animate_core()
        self._refresh_battery()
        self.log(f"JARVIS v{APP_VERSION} online. Press 'C' to toggle chat bar.")

    def _apply_window_icon(self):
        for name in ("jarvis.ico", "logo.ico"):
            ico_path = resource_path(name)
            if ico_path.exists():
                try:
                    self.iconbitmap(default=str(ico_path))
                except Exception:
                    pass

        for name in ("jarvis.png", "logo.png"):
            png_path = resource_path(name)
            if png_path.exists():
                try:
                    pil_img = Image.open(png_path).resize((36, 36), Image.Resampling.LANCZOS)
                    self.custom_logo_photo = ImageTk.PhotoImage(pil_img)
                    self.taskbar_icon_photo = ImageTk.PhotoImage(pil_img.resize((64, 64), Image.Resampling.LANCZOS))
                    self.iconphoto(True, self.taskbar_icon_photo)
                    return
                except Exception:
                    pass

        try:
            fallback_img = create_fallback_logo_image(64)
            self.taskbar_icon_photo = ImageTk.PhotoImage(fallback_img)
            self.iconphoto(True, self.taskbar_icon_photo)
        except Exception:
            pass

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

        self.logo_badge = tk.Canvas(header, width=38, height=38, bg=panel_bg, highlightthickness=0)
        self.logo_badge.pack(side="left", padx=(12, 4))
        self._draw_header_logo()

        tk.Label(header, text="JARVIS", fg=cyan, bg=panel_bg, font=("Segoe UI", 18, "bold")).pack(side="left", padx=(2, 10))

        tk.Button(
            header, text="UPDATE", bg="#102842", fg=cyan, bd=0, padx=10, pady=4,
            command=self.check_github_update
        ).pack(side="right", padx=8)
        tk.Button(
            header, text="BUILD SETUP", bg="#102842", fg="#ffd166", bd=0, padx=10, pady=4,
            command=self.build_versioned_installer
        ).pack(side="right", padx=4)
        tk.Button(
            header, text="SCAN APPS", bg="#102842", fg=green, bd=0, padx=10, pady=4,
            command=self.open_app_scanner
        ).pack(side="right", padx=4)
        tk.Label(
            header, text=f"v{APP_VERSION}  |  CLOUD: GROQ-VISION", fg="#7bdff2", bg=panel_bg,
            font=("Consolas", 9)
        ).pack(side="right", padx=12)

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
        tk.Button(
            rec_btns, text="● REC", bg="#4a121b", fg="#ff6b7a", bd=0, padx=10, pady=4,
            command=self._start_rec
        ).pack(side="left", expand=True, fill="x", padx=(0, 4))
        tk.Button(
            rec_btns, text="■ STOP", bg="#132942", fg="#dceeff", bd=0, padx=10, pady=4,
            command=self._stop_rec
        ).pack(side="left", expand=True, fill="x", padx=2)
        tk.Button(
            rec_btns, text="SAVE", bg="#132942", fg=cyan, bd=0, padx=10, pady=4,
            command=self._save_rec
        ).pack(side="left", expand=True, fill="x", padx=(4, 0))

        # Active Connections & App Guard Card
        conn_card = tk.Frame(left, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, padx=10, pady=8)
        conn_card.pack(fill="both", expand=True)
        tk.Label(conn_card, text="ACTIVE CONNECTIONS & APP GUARD", fg=cyan, bg=panel_bg, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 6))

        self.apps_lbl = tk.Label(
            conn_card, text=f"ALL PC APPS: {len(self.allowed_apps)} AUTHORIZED",
            fg=green, bg=panel_bg, font=("Consolas", 8)
        )
        self.apps_lbl.pack(anchor="w", pady=2)
        self.games_lbl = tk.Label(
            conn_card, text="GAME GUARD: ACTIVE (ALL GAMES BLOCKED)",
            fg=amber, bg=panel_bg, font=("Consolas", 8)
        )
        self.games_lbl.pack(anchor="w", pady=2)
        for line in [
            f"GITHUB REPO: {GITHUB_REPO}",
            f"INSTALLER NAME: Jarvis-Setup-v{APP_VERSION}.exe",
            "OS CURSOR: ATTACHED (PyAutoGUI)",
            "FAILSAFE: TOP-LEFT CORNER SLAM"
        ]:
            tk.Label(conn_card, text=line, fg="#9ad4eb", bg=panel_bg, font=("Consolas", 8)).pack(anchor="w", pady=2)

        # CENTER COLUMN (JARVIS Logo Ring + Hidden Lower-Center Chat Bar)
        center = tk.Frame(body, bg=bg)
        center.grid(row=0, column=1, sticky="nsew", padx=4)

        self.hud_canvas = tk.Canvas(center, bg=bg, highlightthickness=0)
        self.hud_canvas.pack(fill="both", expand=True)

        # Hidden Chat Bar placed in lower-center area (toggled by pressing 'C')
        self.chat_frame = tk.Frame(center, bg="#08182b", highlightbackground=cyan, highlightthickness=1, padx=8, pady=6)
        chat_top = tk.Frame(self.chat_frame, bg="#08182b")
        chat_top.pack(fill="x")
        tk.Label(chat_top, text="JARVIS CORE // [PRESS 'C' OR ESC TO HIDE]", fg=cyan, bg="#08182b", font=("Consolas", 8, "bold")).pack(side="left")
        tk.Button(
            chat_top, text="×", bg="#08182b", fg="#7bdff2", bd=0, padx=4, pady=0,
            font=("Consolas", 9, "bold"), command=lambda: self.toggle_chat(False)
        ).pack(side="right")

        chat_row = tk.Frame(self.chat_frame, bg="#08182b")
        chat_row.pack(fill="x", pady=(4, 0))
        self.chat_entry = tk.Entry(
            chat_row, bg="#040c17", fg="#ffffff", insertbackground=cyan,
            bd=1, relief="solid", font=("Segoe UI", 10)
        )
        self.chat_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.chat_entry.bind("<Return>", lambda _e: self._submit_chat())
        self.chat_entry.bind("<Escape>", lambda _e: self.toggle_chat(False))
        tk.Button(
            chat_row, text="SEND", bg="#0088b8", fg="#ffffff", bd=0, padx=12, pady=4,
            font=("Segoe UI", 9, "bold"), command=self._submit_chat
        ).pack(side="left", padx=(6, 0))

        # RIGHT COLUMN
        right = tk.Frame(body, bg=bg)
        right.grid(row=0, column=2, sticky="nsew", padx=(6, 0))

        dir_card = tk.Frame(right, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, padx=10, pady=8)
        dir_card.pack(fill="x", pady=(0, 8))
        tk.Label(dir_card, text="DIRECTIVE INPUT", fg=cyan, bg=panel_bg, font=("Segoe UI", 9, "bold")).pack(anchor="w")
        self.dir_text = tk.Text(
            dir_card, height=5, bg="#050c17", fg="#e6f7ff", insertbackground=cyan,
            bd=1, relief="solid", font=("Segoe UI", 9), wrap="word"
        )
        self.dir_text.pack(fill="x", pady=(6, 6))
        tk.Button(
            dir_card, text="EXECUTE DIRECTIVE", bg="#0088b8", fg="#ffffff", bd=0, pady=6,
            font=("Segoe UI", 9, "bold"), command=self._submit_directive_box
        ).pack(fill="x")

        macro_card = tk.Frame(right, bg=panel_bg, highlightbackground="#164666", highlightthickness=1, padx=10, pady=8)
        macro_card.pack(fill="both", expand=True)
        tk.Label(macro_card, text="QUICK MACROS / SHORTCUTS", fg=cyan, bg=panel_bg, font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 6))

        macros = [
            ("⚡ OPEN ARDUINO IDE & SELECT UNO", "Open Arduino IDE, click Tools, select Board, and choose Arduino Uno"),
            ("📂 OPEN GITHUB REPO IN BROWSER", f"Open browser and navigate to github.com/{GITHUB_REPO}"),
            ("🔌 SCAN ARDUINO SERIAL PORTS", "Open Arduino IDE and check Tools > Port for connected boards"),
        ]
        for label, cmd in macros:
            tk.Button(
                macro_card, text=label, anchor="w", bg="#10243d", fg="#dff6ff", bd=0, padx=8, pady=7,
                font=("Segoe UI", 8, "bold"), command=lambda c=cmd: self.execute_command(c)
            ).pack(fill="x", pady=3)

        tk.Button(
            macro_card, text="🛑 EMERGENCY STOP (TOP-LEFT SLAM)", anchor="w", bg="#3d111a", fg="#ff7a88",
            bd=0, padx=8, pady=7, font=("Segoe UI", 8, "bold"),
            command=lambda: self.log("Emergency stop armed. Slam mouse top-left to halt.")
        ).pack(fill="x", pady=(8, 0))

        # BOTTOM CONSOLE TELEMETRY
        console_card = tk.Frame(self, bg="#040a14", highlightbackground="#164666", highlightthickness=1, height=130)
        console_card.pack(fill="x", padx=12, pady=(4, 10))
        console_card.pack_propagate(False)
        tk.Label(
            console_card, text="JARVIS CONSOLE TELEMETRY  •  PRESS 'C' TO TOGGLE CHAT BAR",
            fg=cyan, bg="#040a14", font=("Consolas", 8, "bold")
        ).pack(anchor="w", padx=8, pady=(4, 0))
        self.console = tk.Text(console_card, bg="#040a14", fg=green, bd=0, font=("Consolas", 9), state="disabled")
        self.console.pack(fill="both", expand=True, padx=8, pady=(2, 6))

    def _draw_header_logo(self):
        c = self.logo_badge
        c.delete("all")
        if self.custom_logo_photo is not None:
            c.create_image(19, 19, image=self.custom_logo_photo)
            return
        c.create_polygon(
            19, 3, 34, 10, 30, 27, 19, 36, 8, 27, 4, 10,
            outline="#00e5ff", fill="#081b2e", width=2
        )
        c.create_oval(11, 11, 27, 27, outline="#00e5ff", width=1)
        c.create_polygon(
            15, 13, 25, 20, 20, 21, 22, 27, 19, 28, 17, 22, 14, 24,
            fill="#00e5ff", outline="#ffffff", width=1
        )

    def log(self, msg: str):
        def _append():
            self.console.configure(state="normal")
            self.console.insert("end", f"> {msg}\n")
            self.console.see("end")
            self.console.configure(state="disabled")
        self.after(0, _append)

    def _on_global_key(self, event):
        if not event.char or event.char.lower() != "c":
            return
        if isinstance(event.widget, tk.Text):
            return
        self.toggle_chat()
        return "break"

    def toggle_chat(self, force=None):
        self.chat_visible = (not self.chat_visible) if force is None else force
        if self.chat_visible:
            self.chat_frame.place(relx=0.5, rely=0.88, anchor="center", relwidth=0.90)
            self.chat_entry.focus_set()
        else:
            self.chat_frame.place_forget()
            self.focus_set()

    def _animate_core(self):
        c = self.hud_canvas
        c.delete("all")
        w = max(c.winfo_width(), 300)
        h = max(c.winfo_height(), 300)
        cx, cy = w // 2, int(h * 0.43)
        r_outer = min(w, h) // 3

        c.create_oval(cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer, outline="#0e4a6b", width=2)
        c.create_oval(cx - r_outer + 18, cy - r_outer + 18, cx + r_outer - 18, cy + r_outer - 18, outline="#00e5ff", width=2)
        for i in range(12):
            ang = math.radians(self.angle + i * 30)
            x1 = cx + (r_outer - 14) * math.cos(ang)
            y1 = cy + (r_outer - 14) * math.sin(ang)
            x2 = cx + (r_outer - 2) * math.cos(ang)
            y2 = cy + (r_outer - 2) * math.sin(ang)
            c.create_line(x1, y1, x2, y2, fill="#00e5ff", width=2)

        if self.custom_logo_photo is not None:
            c.create_image(cx, cy - 4, image=self.custom_logo_photo)
        else:
            c.create_polygon(
                cx, cy - 36, cx + 28, cy - 22, cx + 22, cy + 14, cx, cy + 34,
                cx - 22, cy + 14, cx - 28, cy - 22,
                outline="#00e5ff", fill="#07192c", width=2
            )
            c.create_polygon(
                cx - 7, cy - 14, cx + 12, cy + 2, cx + 2, cy + 4, cx + 6, cy + 16,
                cx, cy + 18, cx - 4, cy + 6, cx - 10, cy + 10,
                fill="#00e5ff", outline="#e6fbff", width=1
            )

        c.create_text(cx, cy + 46, text="JARVIS", fill="#00e5ff", font=("Segoe UI", 10, "bold"))
        c.create_text(cx, cy + 62, text="PRESS 'C' FOR CHAT", fill="#7bdff2", font=("Consolas", 8))

        self.angle = (self.angle + 2) % 360
        self.after(60, self._animate_core)

    def _refresh_battery(self):
        pct, status = get_battery_info()
        self.bat_pct_lbl.configure(text=f"{pct}% POWER")
        self.bat_status_lbl.configure(text=f"STATUS: {status}")
        self.bat_bar.delete("all")
        w = max(self.bat_bar.winfo_width(), 220)
        fill_w = int((w - 4) * (pct / 100.0))
        self.bat_bar.create_rectangle(2, 2, fill_w, 10, fill="#2ef29d", outline="")
        self.after(15000, self._refresh_battery)

    def _start_rec(self):
        self.recording = True
        self.rec_state_lbl.configure(text="STATUS: RECORDING CURSOR & SCREEN...", fg="#ff6b7a")
        self.log("Macro & screen telemetry recording started.")

    def _stop_rec(self):
        self.recording = False
        self.rec_state_lbl.configure(text="STATUS: STANDBY / IDLE", fg="#ffaa00")
        self.log("Recording stopped.")

    def _save_rec(self):
        out = CONFIG_DIR / "last_capture.png"
        ImageGrab.grab().save(out)
        self.log(f"Snapshot saved to {out}")

    def build_versioned_installer(self):
        self.log(f"Building installer for v{APP_VERSION} -> Jarvis-Setup-v{APP_VERSION}.exe ...")
        threading.Thread(target=self._build_installer_worker, daemon=True).start()

    def _build_installer_worker(self):
        repo_root = Path(__file__).resolve().parent
        iss_path = repo_root / "installer.iss"
        if not iss_path.exists():
            self.log("installer.iss not found next to jarvis.py.")
            return

        iscc = find_iscc_exe()
        out_name = f"Jarvis-Setup-v{APP_VERSION}"
        cmd = [
            iscc,
            f"/DAppVersion={APP_VERSION}",
            f"/DOutputBaseFilename={out_name}",
            str(iss_path),
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
            if res.returncode == 0:
                self.log(f"Built {out_name}.exe with version {APP_VERSION}.")
            else:
                err = (res.stderr or res.stdout or "ISCC failed").strip().splitlines()[-1]
                self.log(f"Installer build failed: {err}")
        except Exception as exc:
            self.log(f"Installer build error: {exc}")

    def open_app_scanner(self):
        self.log("Scanning PC for software names (games automatically blocked)...")
        threading.Thread(target=self._scan_worker, daemon=True).start()

    def _scan_worker(self):
        noise_words = (
            "unins", "uninstall", "update", "updater", "crash", "reporter",
            "helper", "service", "daemon", "setup", "install", "redist",
            "vcredist", "webview", "cef", "node", "pythonw", "git-bash",
            "conhost", "wsl", "adb", "ffmpeg", "7z", "elevate", "launcher"
        )
        scan_dirs = [
            Path(os.environ.get("ProgramFiles", "C:\\Program Files")),
            Path(os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")),
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs",
        ]

        found = []
        blocked = 0
        seen_names = set()

        for root_dir in scan_dirs:
            if not root_dir or not root_dir.exists():
                continue
            for app_folder in root_dir.iterdir():
                if not app_folder.is_dir():
                    continue
                for exe in app_folder.rglob("*.exe"):
                    if len(exe.relative_to(app_folder).parts) > 3:
                        continue
                    stem = exe.stem
                    low_stem = stem.lower()
                    low_full = str(exe).lower()

                    if is_game_app(stem, low_full):
                        blocked += 1
                        continue

                    if any(w in low_stem for w in noise_words) or len(stem) < 2:
                        continue

                    clean_name = stem.replace("_", " ").replace("-", " ").strip()
                    key = clean_name.lower()
                    if key in seen_names:
                        continue
                    seen_names.add(key)

                    found.append({"name": clean_name, "path": str(exe)})
                    if len(found) >= 40:
                        break
                if len(found) >= 40:
                    break
            if len(found) >= 40:
                break

        found.sort(key=lambda item: item["name"].lower())
        self.blocked_count = blocked
        self.after(0, lambda: self._show_permission_dialog(found, blocked))

    def _show_permission_dialog(self, found_apps, blocked_count):
        self.games_lbl.configure(text=f"GAME GUARD: {blocked_count} GAMES BLOCKED")
        win = tk.Toplevel(self)
        win.title("JARVIS App Access Permission")
        win.geometry("460x440")
        win.configure(bg="#091526")

        tk.Label(
            win, text="GRANT ACCESS TO SOFTWARE", fg="#00e5ff", bg="#091526",
            font=("Segoe UI", 10, "bold")
        ).pack(anchor="w", padx=12, pady=(10, 4))
        tk.Label(
            win, text=f"Found {len(found_apps)} software items ({blocked_count} games blocked):",
            fg="#b8e0f5", bg="#091526", font=("Segoe UI", 9)
        ).pack(anchor="w", padx=12, pady=(0, 8))

        canvas = tk.Canvas(win, bg="#050c17", highlightthickness=1, highlightbackground="#164666")
        scrollbar = tk.Scrollbar(win, orient="vertical", command=canvas.yview)
        list_frame = tk.Frame(canvas, bg="#050c17")
        list_frame.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=list_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=4)
        scrollbar.pack(side="right", fill="y", padx=(0, 12), pady=4)

        allowed_paths = {a.get("path", "").lower() for a in self.allowed_apps}
        vars_list = []
        for app in found_apps:
            var = tk.BooleanVar(value=(app["path"].lower() in allowed_paths or not allowed_paths))
            cb = tk.Checkbutton(
                list_frame, text=app["name"], variable=var, bg="#050c17", fg="#dff6ff",
                selectcolor="#0f2744", activebackground="#050c17", font=("Consolas", 9)
            )
            cb.pack(anchor="w", padx=6, pady=1)
            vars_list.append((var, app))

        def _save():
            chosen = [app for var, app in vars_list if var.get() and not is_game_app(app["name"], app["path"])]
            ALLOWED_FILE.write_text(json.dumps(chosen, indent=2), encoding="utf-8")
            self.allowed_apps = chosen
            self.apps_lbl.configure(text=f"ALL PC APPS: {len(chosen)} AUTHORIZED")
            self.log(f"Access granted to {len(chosen)} software items ({blocked_count} games blocked).")
            win.destroy()

        btn_row = tk.Frame(win, bg="#091526")
        btn_row.pack(fill="x", padx=12, pady=10)
        tk.Button(
            btn_row, text="GRANT SELECTED ACCESS", bg="#0088b8", fg="#ffffff", bd=0, padx=12, pady=6,
            font=("Segoe UI", 9, "bold"), command=_save
        ).pack(side="right")

    def _submit_chat(self):
        cmd = self.chat_entry.get().strip()
        if not cmd:
            return
        self.chat_entry.delete(0, "end")
        self.execute_command(cmd)

    def _submit_directive_box(self):
        cmd = self.dir_text.get("1.0", "end").strip()
        if not cmd:
            return
        self.execute_command(cmd)

    def _launch_whitelisted_app_if_requested(self, directive: str) -> bool:
        low = directive.lower()
        if "open" not in low and "launch" not in low and "start" not in low:
            return False
        for app in self.allowed_apps:
            name = str(app.get("name", "")).lower()
            path = str(app.get("path", ""))
            if name and len(name) >= 3 and name in low and os.path.exists(path):
                try:
                    subprocess.Popen([path], shell=False)
                    self.log(f"Launched authorized software: {app.get('name')}")
                    return True
                except Exception as exc:
                    self.log(f"Failed to launch {app.get('name')}: {exc}")
        return False

    def execute_command(self, directive: str):
        if is_game_app(directive):
            self.log("BLOCKED BY GAME GUARD: Games cannot be controlled by JARVIS.")
            return
        self.log(f"Directive: {directive}")
        threading.Thread(target=self._run_groq_vision, args=(directive,), daemon=True).start()

    def _run_groq_vision(self, directive: str):
        api_key = get_groq_api_key()
        if not api_key:
            self.log('Missing GROQ_API_KEY. Run in PowerShell: setx GROQ_API_KEY "your_key" and restart JARVIS.')
            return

        if self._launch_whitelisted_app_if_requested(directive):
            time.sleep(2.0)

        sw, sh = pyautogui.size()

        for step in range(1, 5):
            shot = ImageGrab.grab()
            shot.thumbnail((1280, 720))
            buf = io.BytesIO()
            shot.save(buf, format="JPEG", quality=75)
            b64_img = base64.b64encode(buf.getvalue()).decode("utf-8")

            prompt = (
                f"Screen size is {sw}x{sh}. User directive: {directive}\n"
                f"Step {step} of 4. Authorized non-game software: {[a.get('name') for a in self.allowed_apps[:25]]}\n"
                "Look at the screenshot and give the NEXT single screen action using screen coordinates (0 to width, 0 to height).\n"
                "Never open or control games. Reply with ONE JSON object only: "
                '{"action":"click","x":500,"y":300,"text":""} or {"action":"type","text":"..."} or {"action":"done","note":"..."}'
            )

            payload = {
                "model": "qwen/qwen3.8-27b",
                "temperature": 0.1,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}}
                    ]
                }]
            }

            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": f"Jarvis/{APP_VERSION}"
                },
                method="POST"
            )

            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"].strip()
                start, end = content.find("{"), content.rfind("}") + 1
                cmd = json.loads(content[start:end]) if start != -1 else {"action": "done", "note": content}

                if is_game_app(str(cmd.get("text", "")), str(cmd.get("note", ""))):
                    self.log("BLOCKED: Action targeted a game.")
                    return

                act = cmd.get("action")
                if act == "click":
                    raw_x = float(cmd.get("x", sw // 2))
                    raw_y = float(cmd.get("y", sh // 2))
                    if 0.0 <= raw_x <= 1000.0 and 0.0 <= raw_y <= 1000.0 and (sw > 1000 or sh > 1000):
                        if max(raw_x, raw_y) <= 1.0:
                            raw_x *= sw
                            raw_y *= sh
                    x = max(0, min(sw - 1, int(round(raw_x))))
                    y = max(0, min(sh - 1, int(round(raw_y))))
                    pyautogui.moveTo(x, y, duration=0.45)
                    pyautogui.click()
                    self.log(f"[Step {step}] Cursor moved & clicked ({x}, {y}).")
                elif act == "type":
                    txt = str(cmd.get("text", ""))
                    pyautogui.write(txt, interval=0.03)
                    self.log(f"[Step {step}] Typed: {txt}")
                else:
                    self.log(f"[Step {step}] {cmd.get('note', 'Completed.')}")
                    return
            except Exception as exc:
                self.log(f"Groq vision error: {exc}")
                return

    def check_github_update(self):
        self.log(f"Checking github.com/{GITHUB_REPO}/releases/latest ...")
        threading.Thread(target=self._update_worker, daemon=True).start()

    def _update_worker(self):
        url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis-Updater"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                rel = json.loads(resp.read().decode("utf-8"))
            latest = rel.get("tag_name", "").lstrip("v")
            if not latest or latest == APP_VERSION:
                self.log(f"Already up to date (v{APP_VERSION}).")
                return

            expected_name = f"Jarvis-Setup-v{latest}.exe".lower()
            exe_asset = next(
                (a for a in rel.get("assets", []) if a.get("name", "").lower() == expected_name),
                None
            ) or next(
                (a for a in rel.get("assets", []) if a.get("name", "").lower().endswith(".exe")),
                None
            )
            if not exe_asset:
                self.log(f"Release v{latest} has no .exe asset attached (only source archives). Check GitHub Actions.")
                return

            exe_url = exe_asset.get("browser_download_url")
            asset_filename = exe_asset.get("name", f"Jarvis-Setup-v{latest}.exe")
            installer_path = CONFIG_DIR / asset_filename
            urllib.request.urlretrieve(exe_url, installer_path)
            subprocess.Popen([str(installer_path)], shell=False)
            self.log(f"Downloaded {asset_filename} (v{latest}) and launched update.")
        except Exception as exc:
            self.log(f"Update check failed: {exc}")


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    app = JarvisApp()
    app.mainloop()
