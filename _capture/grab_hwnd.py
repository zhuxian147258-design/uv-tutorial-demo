import ctypes, sys, time
from ctypes import wintypes
from PIL import ImageGrab

user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    user32.SetProcessDPIAware()

targets = sys.argv[1].split(",")
for i, h in enumerate(targets):
    hwnd = int(h)
    user32.ShowWindow(hwnd, 9)
    try:
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass
    time.sleep(1.0)
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    l, t, r, b = rect.left, rect.top, rect.right, rect.bottom
    print("rect", l, t, r, b, r - l, b - t)
    img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
    out = f"C:\\deep seek\\uv-demo\\_capture\\win_{hwnd}_{i}.png"
    img.save(out)
    print("saved", out, img.size)
