import os, sys, time, json, base64, io, threading, subprocess
import tkinter as tk
from tkinter import scrolledtext
import mss, pyautogui, requests
from PIL import Image

APP_VERSION = "1.0.0"
GITHUB_REPO = "LightningBlade/Jarvis"
CONFIG_FILE = os.path.join(os.getenv("APPDATA"), "jarvis_config.json")

pyautogui.FAILSAFE = True  # Move mouse to top-left corner to abort immediately
pyautogui.PAUSE = 0.4

def check_github_update(log_fn):
    try:
        api_url = f"https://github.com{GITHUB_REPO}/releases/latest"
        r = requests.get(api_url, headers={"Accept": "application/vnd.github+json"}, timeout=5).json()
        latest_tag = r.get("tag_name", "").lstrip("v")
        if latest_tag and latest_tag != APP_VERSION and getattr(sys, "frozen", False):
            for asset in r.get("assets", []):
                if asset["name"] == "Jarvis.exe":
                    log_fn(f"Updating Jarvis to v{latest_tag} from GitHub...")
                    new_exe = sys.executable + ".new"
                    with open(new_exe, "wb") as f:
                        f.write(requests.get(asset["browser_download_url"], timeout=30).content)
                    bat = os.path.join(os.getenv("TEMP"), "update_jarvis.bat")
                    with open(bat, "w") as f:
                        f.write(f'@echo off\ntimeout /t 2 >nul\nmove /y "{new_exe}" "{sys.executable}"\nstart "" "{sys.executable}"\n')
                    subprocess.Popen(["cmd", "/c", bat], creationflags=subprocess.CREATE_NO_WINDOW)
                    os._exit(0)
        log_fn(f"Jarvis v{APP_VERSION} is up to date.")
    except Exception:
        log_fn(f"Jarvis v{APP_VERSION} ready.")

def run_agent(api_key, task, log_fn, btn):
    screen_w, screen_h = pyautogui.size()
    sys_prompt = f"""You control a Windows PC ({screen_w}x{screen_h}). Look at the screenshot and perform the user's task step by step.
Reply ONLY with valid JSON:
{{"action": "click", "x": 500, "y": 300, "reason": "clicking Tools menu"}}
{{"action": "double_click", "x": 500, "y": 300, "reason": "opening Arduino IDE"}}
{{"action": "type", "text": "hello", "enter": true, "reason": "typing command"}}
{{"action": "hotkey", "keys": ["ctrl", "u"], "reason": "uploading sketch"}}
{{"action": "done", "reason": "task finished"}}"""

    try:
        for step in range(15):
            with mss.mss() as sct:
                shot = sct.grab(sct.monitors[1])
                img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                img.thumbnail((1280, 720))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=70)
                b64 = base64.b64encode(buf.getvalue()).decode()

            response = requests.post(
                "https://groq.com",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": "qwen/qwen3.8-27b",
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": sys_prompt},
                        {"role": "user", "content": [
                            {"type": "text", "text": f"Task: {task} (Step {step+1})"},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
                        ]}
                    ]
                },
                timeout=30
            )
            res = response.json()
            if "error" in res:
                log_fn(f"Groq API Error: {res['error'].get('message', 'Unknown error')}")
                break

            reply = res["choices"][0]["message"]["content"].strip()
            if "```" in reply:
                reply = reply.split("```")[1].replace("json", "", 1).strip()
            cmd = json.loads(reply)
            log_fn(f"Step {step+1}: {cmd.get('reason')}")

            act = cmd["action"]
            if act == "done":
                break
            elif act == "click":
                pyautogui.moveTo(int(cmd["x"]), int(cmd["y"]), duration=0.35)
                pyautogui.click()
            elif act == "double_click":
                pyautogui.moveTo(int(cmd["x"]), int(cmd["y"]), duration=0.35)
                pyautogui.doubleClick()
            elif act == "type":
                pyautogui.write(str(cmd["text"]), interval=0.04)
                if cmd.get("enter"):
                    pyautogui.press("enter")
            elif act == "hotkey":
                pyautogui.hotkey(*cmd["keys"])
            time.sleep(1.0)
    except Exception as e:
        log_fn(f"Error: {e}")
    finally:
        btn.config(state="normal")

# --- Native Windows GUI (Edit colors/buttons here on GitHub to update your app!) ---
root = tk.Tk()
root.title(f"JARVIS v{APP_VERSION}")
root.geometry("360x360")
root.configure(bg="#090d16")
root.attributes("-topmost", True)

tk.Label(root, text=f"⚡ JARVIS v{APP_VERSION}", fg="#38bdf8", bg="#090d16", font=("Segoe UI", 12, "bold")).pack(pady=(8, 4))

saved_key = ""
if os.path.exists(CONFIG_FILE):
    try:
        with open(CONFIG_FILE, "r") as f:
            saved_key = json.load(f).get("api_key", "")
    except Exception:
        pass

key_entry = tk.Entry(root, show="*", bg="#111827", fg="white", insertbackground="white", relief="flat")
key_entry.insert(0, saved_key)
key_entry.pack(fill="x", padx=12, pady=4)

btn_frame = tk.Frame(root, bg="#090d16")
btn_frame.pack(fill="x", padx=12, pady=4)

prompt_box = tk.Text(root, height=3, bg="#111827", fg="white", insertbackground="white", relief="flat", font=("Segoe UI", 9))
prompt_box.pack(fill="x", padx=12, pady=4)

def set_task(t):
    prompt_box.delete("1.0", "end")
    prompt_box.insert("1.0", t)

tk.Button(btn_frame, text="🔌 Arduino Upload", bg="#1e293b", fg="white", relief="flat",
          command=lambda: set_task("Open Arduino IDE, select Tools > Board > Arduino Uno, and click Upload")).pack(side="left", expand=True, fill="x", padx=(0, 3))
tk.Button(btn_frame, text="🐙 Open GitHub", bg="#1e293b", fg="white", relief="flat",
          command=lambda: set_task("Open browser, go to https://github.com, and open my repositories")).pack(side="left", expand=True, fill="x", padx=(3, 0))

log_box = scrolledtext.ScrolledText(root, height=7, bg="#030712", fg="#38bdf8", font=("Consolas", 8), relief="flat")
log_box.pack(fill="both", expand=True, padx=12, pady=6)

def log(msg):
    log_box.insert("end", f"> {msg}\n")
    log_box.see("end")

def start():
    k = key_entry.get().strip()
    t = prompt_box.get("1.0", "end").strip()
    if not k or not t:
        return log("Enter Groq API key and command first.")
    with open(CONFIG_FILE, "w") as f:
        json.dump({"api_key": k}, f)
    run_btn.config(state="disabled")
    log("Executing...")
    threading.Thread(target=run_agent, args=(k, t, log, run_btn), daemon=True).start()

run_btn = tk.Button(root, text="▶ Activate Jarvis", bg="#0284c7", fg="white", font=("Segoe UI", 10, "bold"), relief="flat", command=start)
run_btn.pack(fill="x", padx=12, pady=(0, 10))

log("Slam mouse to top-left corner to emergency stop.")
threading.Thread(target=check_github_update, args=(log,), daemon=True).start()
root.mainloop()
