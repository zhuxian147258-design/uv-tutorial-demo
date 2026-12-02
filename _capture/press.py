import ctypes
import sys
import time
from ctypes import wintypes

user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    user32.SetProcessDPIAware()

hwnd = int(sys.argv[1])
keys = sys.argv[2].split(",")

VK = {
    "ESC": 0x1B, "END": 0x23, "HOME": 0x24, "PAGEDOWN": 0x22, "PAGEUP": 0x21,
    "CTRL": 0x11, "MINUS": 0xBD, "PLUS": 0xBB, "ZERO": 0x30,
}
KEYEVENTF_KEYUP = 0x0002

user32.ShowWindow(hwnd, 9)
try:
    user32.SetForegroundWindow(hwnd)
except Exception:
    pass
time.sleep(0.8)

for spec in keys:
    spec = spec.strip().upper()
    if spec == "MAX":
        user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
        time.sleep(1.0)
        continue
    parts = [p.strip() for p in spec.split("+")]
    mods = [p for p in parts if p == "CTRL"]
    base = [p for p in parts if p not in mods]
    for m in mods:
        user32.keybd_event(VK[m], 0, 0, 0)
    for k in base:
        vk = VK.get(k) or (ord(k) if len(k) == 1 else 0)
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
    for m in reversed(mods):
        user32.keybd_event(VK[m], 0, KEYEVENTF_KEYUP, 0)
    time.sleep(0.6)

print("keys sent:", keys)
