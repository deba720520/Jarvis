"""
╔══════════════════════════════════════════════════════════════╗
║             JARVIS AI ASSISTANT  v3.1                        ║
║──────────────────────────────────────────────────────────────║
║  🎙️  Voice Recognition  |  🧠 Gemini AI  |  🗣️  TTS         ║
║  🖥️  System Control     |  📁 File Mgmt  |  🌐 Web Auto      ║
║  📸  Screenshot         |  ⏰ Timers     |  🔋 Monitoring     ║
╚══════════════════════════════════════════════════════════════╝

Author : Debasish Pradhan
Version: 3.1  (Fixed — new google-genai SDK + PyAudio patch)

REQUIRED INSTALLS (run in order):
    python -m pip install pipwin
    python -m pipwin install pyaudio
    python -m pip install pyttsx3 SpeechRecognition google-genai
    python -m pip install deep-translator pyautogui psutil pyperclip
    python -m pip install screen-brightness-control pycaw comtypes
"""

# ──────────────────────────────────────────────────────────────
# 📦  IMPORTS
# ──────────────────────────────────────────────────────────────
import os
import sys
import time
import shutil
import subprocess
import threading
import webbrowser
import datetime
import platform
import ctypes
import re

import pyautogui
import psutil
import pyperclip
import pyttsx3
import speech_recognition as sr

# ✅ NEW Gemini SDK (google-genai replaces google-generativeai)
from google import genai

from deep_translator import GoogleTranslator

# ── Optional: precise volume control (Windows) ────────────────
try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from ctypes import cast, POINTER
    from comtypes import CLSCTX_ALL
    PYCAW_OK = True
except ImportError:
    PYCAW_OK = False

# ── Optional: screen brightness ───────────────────────────────
try:
    import screen_brightness_control as sbc
    SBC_OK = True
except ImportError:
    SBC_OK = False


# ──────────────────────────────────────────────────────────────
# 🔧  CONFIGURATION
# ──────────────────────────────────────────────────────────────
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"   # 🔑 Replace with your key
MODEL_NAME     = "gemini-1.5-flash"      # ✅ No "models/" prefix in new SDK

# ✅ New SDK client setup
client = genai.Client(api_key=GEMINI_API_KEY)

SCREENSHOT_DIR = os.path.join(os.path.expanduser("~"), "Pictures", "Jarvis_Screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

# Common Windows app paths — adjust if needed
APP_PATHS: dict[str, str] = {
    "chrome"        : r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "firefox"       : r"C:\Program Files\Mozilla Firefox\firefox.exe",
    "edge"          : r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "vscode"        : r"C:\Users\{user}\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    "word"          : r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
    "excel"         : r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
    "powerpoint"    : r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE",
    "vlc"           : r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    "spotify"       : r"C:\Users\{user}\AppData\Roaming\Spotify\Spotify.exe",
    "discord"       : r"C:\Users\{user}\AppData\Local\Discord\Update.exe",
    "notepad"       : "notepad.exe",
    "calculator"    : "calc.exe",
    "paint"         : "mspaint.exe",
    "explorer"      : "explorer.exe",
    "task manager"  : "taskmgr.exe",
    "cmd"           : "cmd.exe",
    "powershell"    : "powershell.exe",
}

FOLDERS: dict[str, str] = {
    "desktop"   : os.path.join(os.path.expanduser("~"), "Desktop"),
    "downloads" : os.path.join(os.path.expanduser("~"), "Downloads"),
    "documents" : os.path.join(os.path.expanduser("~"), "Documents"),
    "pictures"  : os.path.join(os.path.expanduser("~"), "Pictures"),
    "music"     : os.path.join(os.path.expanduser("~"), "Music"),
    "videos"    : os.path.join(os.path.expanduser("~"), "Videos"),
}


# ──────────────────────────────────────────────────────────────
# 🔊  SPEECH ENGINE
# ──────────────────────────────────────────────────────────────
engine = pyttsx3.init()
engine.setProperty("rate", 170)

def speak(text: str) -> None:
    print(f"\n🤖 Jarvis: {text}")
    engine.say(text)
    engine.runAndWait()

recognizer = sr.Recognizer()
mic         = sr.Microphone()

def listen() -> str:
    try:
        with mic as source:
            print("\n🎧 Listening…")
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio = recognizer.listen(source, timeout=8, phrase_time_limit=10)
        query = recognizer.recognize_google(audio)
        print(f"👤 You: {query}")
        return query
    except sr.UnknownValueError:
        speak("Sorry, I didn't catch that.")
        return ""
    except sr.RequestError as e:
        speak(f"Speech service error: {e}")
        return ""
    except sr.WaitTimeoutError:
        return ""
    except Exception as e:
        print(f"[listen error] {e}")
        return ""


# ──────────────────────────────────────────────────────────────
# 🌐  TRANSLATION + GEMINI  (✅ updated to new SDK)
# ──────────────────────────────────────────────────────────────
def translate_text(text: str, target: str = "en") -> str:
    try:
        return GoogleTranslator(source="auto", target=target).translate(text)
    except Exception:
        return text

def ask_gemini(prompt: str, lang: str = "en") -> str:
    try:
        # ✅ New SDK call syntax
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
        )
        answer = response.text if response and response.text else "No response from Gemini."
    except Exception as e:
        answer = f"Gemini error: {e}"
    return translate_text(answer, lang)


# ──────────────────────────────────────────────────────────────
# 🔊  VOLUME CONTROL
# ──────────────────────────────────────────────────────────────
def _get_volume_interface():
    if not PYCAW_OK:
        return None
    devices   = AudioUtilities.GetSpeakers()
    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))

def volume_up(step: int = 10) -> str:
    if PYCAW_OK:
        vol     = _get_volume_interface()
        current = round(vol.GetMasterVolumeLevelScalar() * 100)
        vol.SetMasterVolumeLevelScalar(min((current + step) / 100, 1.0), None)
        return f"Volume increased to {min(current + step, 100)}%."
    for _ in range(step // 2):
        pyautogui.press("volumeup")
    return "Volume increased."

def volume_down(step: int = 10) -> str:
    if PYCAW_OK:
        vol     = _get_volume_interface()
        current = round(vol.GetMasterVolumeLevelScalar() * 100)
        vol.SetMasterVolumeLevelScalar(max((current - step) / 100, 0.0), None)
        return f"Volume decreased to {max(current - step, 0)}%."
    for _ in range(step // 2):
        pyautogui.press("volumedown")
    return "Volume decreased."

def mute_volume() -> str:
    if PYCAW_OK:
        vol = _get_volume_interface()
        vol.SetMute(not vol.GetMute(), None)
        return f"Volume {'muted' if vol.GetMute() else 'unmuted'}."
    pyautogui.press("volumemute")
    return "Volume toggled."

def set_volume(level: int) -> str:
    level = max(0, min(level, 100))
    if PYCAW_OK:
        vol = _get_volume_interface()
        vol.SetMasterVolumeLevelScalar(level / 100, None)
        return f"Volume set to {level}%."
    return "pycaw not installed — cannot set exact volume."

def get_volume() -> str:
    if PYCAW_OK:
        vol   = _get_volume_interface()
        level = round(vol.GetMasterVolumeLevelScalar() * 100)
        muted = vol.GetMute()
        return f"Volume is at {level}%{' (muted)' if muted else ''}."
    return "Cannot read volume without pycaw."


# ──────────────────────────────────────────────────────────────
# 💡  BRIGHTNESS CONTROL
# ──────────────────────────────────────────────────────────────
def brightness_up(step: int = 10) -> str:
    if SBC_OK:
        cur = sbc.get_brightness(display=0)[0]
        sbc.set_brightness(min(cur + step, 100), display=0)
        return f"Brightness increased to {min(cur + step, 100)}%."
    return "screen_brightness_control not installed."

def brightness_down(step: int = 10) -> str:
    if SBC_OK:
        cur = sbc.get_brightness(display=0)[0]
        sbc.set_brightness(max(cur - step, 10), display=0)
        return f"Brightness decreased to {max(cur - step, 10)}%."
    return "screen_brightness_control not installed."

def set_brightness(level: int) -> str:
    level = max(10, min(level, 100))
    if SBC_OK:
        sbc.set_brightness(level, display=0)
        return f"Brightness set to {level}%."
    return "screen_brightness_control not installed."


# ──────────────────────────────────────────────────────────────
# 🔋  SYSTEM MONITORING
# ──────────────────────────────────────────────────────────────
def battery_status() -> str:
    bat = psutil.sensors_battery()
    if not bat:
        return "No battery detected — running on AC power."
    pct      = round(bat.percent)
    charging = "charging" if bat.power_plugged else "discharging"
    if bat.secsleft > 0 and not bat.power_plugged:
        mins = bat.secsleft // 60
        return f"Battery is at {pct}%, {charging}. About {mins} minutes remaining."
    return f"Battery is at {pct}%, {charging}."

def system_info() -> str:
    cpu   = psutil.cpu_percent(interval=1)
    ram   = psutil.virtual_memory()
    disk  = psutil.disk_usage("/")
    uname = platform.uname()
    return (
        f"System: {uname.system} {uname.release}, "
        f"CPU: {cpu}% used, "
        f"RAM: {ram.percent}% ({ram.used // (1024**2)} MB / {ram.total // (1024**2)} MB), "
        f"Disk: {disk.percent}% ({disk.used // (1024**3)} GB / {disk.total // (1024**3)} GB)."
    )

def cpu_usage() -> str:
    return f"CPU usage is {psutil.cpu_percent(interval=1)}%."

def ram_usage() -> str:
    r = psutil.virtual_memory()
    return f"RAM: {r.used // (1024**2)} MB used of {r.total // (1024**2)} MB ({r.percent}%)."

def running_processes(top_n: int = 5) -> str:
    procs = sorted(
        psutil.process_iter(["name", "cpu_percent"]),
        key=lambda p: p.info["cpu_percent"] or 0,
        reverse=True
    )[:top_n]
    names = [p.info["name"] for p in procs if p.info["name"]]
    return "Top processes: " + ", ".join(names) + "."

def kill_process(name: str) -> str:
    killed = []
    for proc in psutil.process_iter(["name", "pid"]):
        if name.lower() in (proc.info["name"] or "").lower():
            proc.kill()
            killed.append(proc.info["name"])
    return f"Killed: {', '.join(killed)}." if killed else f"No process named '{name}' found."

def network_status() -> str:
    stats = psutil.net_io_counters()
    sent  = stats.bytes_sent // (1024 ** 2)
    recv  = stats.bytes_recv // (1024 ** 2)
    return f"Network — Sent: {sent} MB, Received: {recv} MB."


# ──────────────────────────────────────────────────────────────
# 🖥️  APP CONTROL
# ──────────────────────────────────────────────────────────────
def open_app(name: str) -> str:
    path = APP_PATHS.get(name.lower())
    if path:
        path = path.replace("{user}", os.getenv("USERNAME", "User"))
        try:
            subprocess.Popen(path, shell=True)
            return f"Opening {name}."
        except Exception as e:
            return f"Could not open {name}: {e}"
    try:
        subprocess.Popen(name, shell=True)
        return f"Trying to open {name}."
    except Exception:
        return f"Application '{name}' not found."

def close_app(name: str) -> str:
    return kill_process(name)

def lock_screen() -> str:
    ctypes.windll.user32.LockWorkStation()
    return "Screen locked."

def sleep_system() -> str:
    os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
    return "Going to sleep."

def shutdown(delay: int = 10) -> str:
    os.system(f"shutdown /s /t {delay}")
    return f"Shutting down in {delay} seconds. Say cancel shutdown to abort."

def restart(delay: int = 10) -> str:
    os.system(f"shutdown /r /t {delay}")
    return f"Restarting in {delay} seconds."

def cancel_shutdown() -> str:
    os.system("shutdown /a")
    return "Shutdown cancelled."

def empty_recycle_bin() -> str:
    try:
        import winshell
        winshell.recycle_bin().empty(confirm=False, show_progress=False, sound=False)
        return "Recycle bin emptied."
    except ImportError:
        os.system("PowerShell -Command Clear-RecycleBin -Force")
        return "Recycle bin emptied."


# ──────────────────────────────────────────────────────────────
# 📁  FILE MANAGEMENT
# ──────────────────────────────────────────────────────────────
def open_folder(name: str) -> str:
    path = FOLDERS.get(name.lower(), name)
    if os.path.exists(path):
        os.startfile(path)
        return f"Opening {name} folder."
    return f"Folder '{name}' not found."

def create_folder(name: str, location: str = "Desktop") -> str:
    base = FOLDERS.get(location.lower(), FOLDERS["desktop"])
    path = os.path.join(base, name)
    os.makedirs(path, exist_ok=True)
    return f"Folder '{name}' created on {location}."

def create_text_file(name: str, location: str = "Desktop", content: str = "") -> str:
    base = FOLDERS.get(location.lower(), FOLDERS["desktop"])
    path = os.path.join(base, name)
    with open(path, "w") as f:
        f.write(content)
    return f"File '{name}' created on {location}."

def delete_path(path: str) -> str:
    if os.path.isfile(path):
        os.remove(path)
        return f"File deleted: {path}"
    elif os.path.isdir(path):
        shutil.rmtree(path)
        return f"Folder deleted: {path}"
    return f"Path not found: {path}"

def list_files(folder: str = "downloads") -> str:
    path = FOLDERS.get(folder.lower(), folder)
    if not os.path.exists(path):
        return f"Folder '{folder}' not found."
    files = os.listdir(path)[:10]
    return f"Files in {folder}: " + ", ".join(files) + "."

def find_file(name: str, search_in: str = "Documents") -> str:
    base    = FOLDERS.get(search_in.lower(), FOLDERS["documents"])
    matches = []
    for root, _, files in os.walk(base):
        for f in files:
            if name.lower() in f.lower():
                matches.append(os.path.join(root, f))
    if matches:
        return f"Found {len(matches)} file(s): " + "; ".join(matches[:3])
    return f"No files matching '{name}' in {search_in}."

def copy_to_clipboard(text: str) -> str:
    pyperclip.copy(text)
    return "Copied to clipboard."

def read_clipboard() -> str:
    return f"Clipboard contains: {pyperclip.paste()}"


# ──────────────────────────────────────────────────────────────
# 📸  SCREENSHOT
# ──────────────────────────────────────────────────────────────
def take_screenshot(name: str = "") -> str:
    ts    = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    fname = f"{name or 'screenshot'}_{ts}.png"
    path  = os.path.join(SCREENSHOT_DIR, fname)
    pyautogui.screenshot(path)
    return f"Screenshot saved to {path}"


# ──────────────────────────────────────────────────────────────
# ⌨️  KEYBOARD SHORTCUTS / WINDOW CONTROL
# ──────────────────────────────────────────────────────────────
def minimize_all() -> str:
    pyautogui.hotkey("win", "d")
    return "All windows minimized."

def maximize_window() -> str:
    pyautogui.hotkey("win", "up")
    return "Window maximized."

def switch_window() -> str:
    pyautogui.hotkey("alt", "tab")
    return "Switching window."

def do_copy() -> str:
    pyautogui.hotkey("ctrl", "c")
    return "Copied."

def do_paste() -> str:
    pyautogui.hotkey("ctrl", "v")
    return "Pasted."

def do_undo() -> str:
    pyautogui.hotkey("ctrl", "z")
    return "Undone."

def type_text(text: str) -> str:
    pyautogui.write(text, interval=0.05)
    return f"Typed: {text}"

def press_key(key: str) -> str:
    pyautogui.press(key)
    return f"Pressed {key}."


# ──────────────────────────────────────────────────────────────
# 🌐  WEB AUTOMATION
# ──────────────────────────────────────────────────────────────
def web_search(query: str, engine_name: str = "google") -> str:
    engines = {
        "google"  : f"https://www.google.com/search?q={query.replace(' ', '+')}",
        "youtube" : f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}",
        "bing"    : f"https://www.bing.com/search?q={query.replace(' ', '+')}",
    }
    webbrowser.open(engines.get(engine_name, engines["google"]))
    return f"Searching '{query}' on {engine_name}."

def open_website(url: str) -> str:
    if not url.startswith("http"):
        url = "https://" + url
    webbrowser.open(url)
    return f"Opening {url}."

def open_youtube() -> str:
    webbrowser.open("https://www.youtube.com")
    return "Opening YouTube."

def open_gmail() -> str:
    webbrowser.open("https://mail.google.com")
    return "Opening Gmail."

def open_maps(location: str = "") -> str:
    webbrowser.open(f"https://www.google.com/maps/search/{location.replace(' ', '+')}")
    return f"Opening maps for '{location}'."

def play_youtube(query: str) -> str:
    webbrowser.open(f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}")
    return f"Searching '{query}' on YouTube."


# ──────────────────────────────────────────────────────────────
# ⏰  TIME, DATE, TIMERS
# ──────────────────────────────────────────────────────────────
def get_time() -> str:
    return f"It's {datetime.datetime.now().strftime('%I:%M %p')}."

def get_date() -> str:
    return f"Today is {datetime.datetime.now().strftime('%A, %B %d, %Y')}."

def get_datetime() -> str:
    return get_date() + " " + get_time()

_timers: dict[str, threading.Timer] = {}

def set_timer(seconds: int, label: str = "Timer") -> str:
    def _ring():
        speak(f"{label} is up!")
    t = threading.Timer(seconds, _ring)
    _timers[label] = t
    t.start()
    return f"{label} set for {seconds // 60} minute(s)." if seconds >= 60 else f"{label} set for {seconds} second(s)."

def cancel_timer(label: str = "Timer") -> str:
    if label in _timers:
        _timers[label].cancel()
        del _timers[label]
        return f"{label} cancelled."
    return f"No timer named '{label}' found."

def parse_duration(text: str) -> int:
    total = 0
    for match in re.finditer(r"(\d+)\s*(hour|hr|minute|min|second|sec)", text):
        val, unit = int(match.group(1)), match.group(2)
        if unit.startswith("h"):
            total += val * 3600
        elif unit.startswith("m"):
            total += val * 60
        else:
            total += val
    return total or 60


# ──────────────────────────────────────────────────────────────
# 🧠  SMART COMMAND ROUTER
# ──────────────────────────────────────────────────────────────
def route_command(cmd: str) -> str | None:
    c = cmd.lower().strip()

    # ── Time / Date ───────────────────────────────────────────
    if any(x in c for x in ["what time", "current time", "what's the time"]):
        return get_time()
    if any(x in c for x in ["what date", "today's date", "what day"]):
        return get_date()
    if "date and time" in c or "time and date" in c:
        return get_datetime()

    # ── Volume ────────────────────────────────────────────────
    if "volume up" in c or "increase volume" in c:
        return volume_up()
    if "volume down" in c or "decrease volume" in c or "reduce volume" in c:
        return volume_down()
    if "unmute" in c:
        return mute_volume()
    if "mute" in c:
        return mute_volume()
    m = re.search(r"set volume (?:to )?(\d+)", c)
    if m:
        return set_volume(int(m.group(1)))
    if "what is the volume" in c or "current volume" in c:
        return get_volume()

    # ── Brightness ────────────────────────────────────────────
    if "brightness up" in c or "increase brightness" in c:
        return brightness_up()
    if "brightness down" in c or "decrease brightness" in c or "reduce brightness" in c:
        return brightness_down()
    m = re.search(r"set brightness (?:to )?(\d+)", c)
    if m:
        return set_brightness(int(m.group(1)))

    # ── Screenshot ────────────────────────────────────────────
    if "take screenshot" in c or "screenshot" in c:
        return take_screenshot()

    # ── System Info ───────────────────────────────────────────
    if "system info" in c or "pc status" in c:
        return system_info()
    if "battery" in c:
        return battery_status()
    if "cpu" in c:
        return cpu_usage()
    if "ram" in c or "memory" in c:
        return ram_usage()
    if "network" in c or "internet usage" in c:
        return network_status()
    if "running processes" in c or "top processes" in c:
        return running_processes()
    m = re.search(r"kill (.+)", c)
    if m:
        return kill_process(m.group(1).strip())

    # ── App Control ───────────────────────────────────────────
    for app in APP_PATHS:
        if f"open {app}" in c:
            return open_app(app)
        if f"close {app}" in c or f"kill {app}" in c:
            return close_app(app)

    # ── Folder Navigation ─────────────────────────────────────
    for folder in FOLDERS:
        if f"open {folder}" in c:
            return open_folder(folder)

    m = re.search(r"list files in (.+)", c)
    if m:
        return list_files(m.group(1).strip())

    m = re.search(r"find (?:file )?(.+?) in (.+)", c)
    if m:
        return find_file(m.group(1).strip(), m.group(2).strip())
    m = re.search(r"find (?:file )?(.+)", c)
    if m:
        return find_file(m.group(1).strip())

    m = re.search(r"create folder (.+)", c)
    if m:
        return create_folder(m.group(1).strip())
    m = re.search(r"create file (.+)", c)
    if m:
        return create_text_file(m.group(1).strip())

    # ── Clipboard ─────────────────────────────────────────────
    if "read clipboard" in c or "what's in clipboard" in c:
        return read_clipboard()
    m = re.search(r"copy (.+) to clipboard", c)
    if m:
        return copy_to_clipboard(m.group(1).strip())

    # ── Web / Search ──────────────────────────────────────────
    m = re.search(r"search(?: for)? (.+?) on (youtube|google|bing)", c)
    if m:
        return web_search(m.group(1).strip(), m.group(2).strip())
    m = re.search(r"(?:play|search) (.+?) on youtube", c)
    if m:
        return play_youtube(m.group(1).strip())
    if "open youtube" in c or ("youtube" in c and "open" in c):
        return open_youtube()
    if "open gmail" in c or "open mail" in c:
        return open_gmail()
    m = re.search(r"(?:google|search(?: for)?) (.+)", c)
    if m:
        return web_search(m.group(1).strip())
    m = re.search(r"(?:open|go to) (?:website )?([\w.]+\.\w+)", c)
    if m:
        return open_website(m.group(1).strip())
    m = re.search(r"directions? to (.+)", c)
    if m:
        return open_maps(m.group(1).strip())
    m = re.search(r"map(?:s)? (?:of|for) (.+)", c)
    if m:
        return open_maps(m.group(1).strip())

    # ── Window Management ─────────────────────────────────────
    if "minimize" in c and "all" in c:
        return minimize_all()
    if "maximize" in c:
        return maximize_window()
    if "switch window" in c or "alt tab" in c:
        return switch_window()

    # ── Keyboard ──────────────────────────────────────────────
    m = re.search(r"type (.+)", c)
    if m:
        return type_text(m.group(1).strip())
    if "copy" in c and "clipboard" not in c:
        return do_copy()
    if "paste" in c:
        return do_paste()
    if "undo" in c:
        return do_undo()

    # ── Timers ────────────────────────────────────────────────
    m = re.search(r"set (?:a )?timer (?:for )?(.+)", c)
    if m:
        return set_timer(parse_duration(m.group(1)))
    m = re.search(r"remind me (?:in )?(.+?) (?:to )?(.+)", c)
    if m:
        return set_timer(parse_duration(m.group(1)), m.group(2).strip())
    m = re.search(r"cancel timer(?: (.+))?", c)
    if m:
        return cancel_timer(m.group(1) or "Timer")

    # ── System Commands ───────────────────────────────────────
    if "lock" in c and ("screen" in c or "computer" in c):
        return lock_screen()
    if "sleep" in c and ("computer" in c or "pc" in c or "system" in c):
        return sleep_system()
    if "cancel shutdown" in c:
        return cancel_shutdown()
    if "shutdown" in c or "shut down" in c:
        return shutdown()
    if "restart" in c or "reboot" in c:
        return restart()
    if "empty recycle bin" in c or "clear recycle bin" in c:
        return empty_recycle_bin()

    return None   # Fall through to Gemini


# ──────────────────────────────────────────────────────────────
# 🚀  MAIN LOOP
# ──────────────────────────────────────────────────────────────
EXIT_WORDS = {"exit", "quit", "bye", "goodbye", "stop", "shut up"}

def main():
    speak("Hello, I am Jarvis version 3.1. Ready for your commands.")

    while True:
        query = listen().strip()
        if not query:
            continue

        if any(w in query.lower() for w in EXIT_WORDS):
            speak("Goodbye! Signing off.")
            break

        response = route_command(query)
        if response:
            speak(response)
            continue

        speak("Let me think about that.")
        speak(ask_gemini(query))


# ──────────────────────────────────────────────────────────────
# 🧩  ENTRY POINT
# ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        speak("Goodbye! Jarvis signing off.")