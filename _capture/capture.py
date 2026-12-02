import ctypes, sys, time
from ctypes import wintypes
from PIL import ImageGrab

user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    user32.SetProcessDPIAware()

TITLE_SUB = sys.argv[1]
OUT = sys.argv[2]
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def find(sub):
    hits = []

    def cb(h, l):
        n = user32.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(h, b, n + 1)
            if sub.lower() in b.value.lower() and user32.IsWindowVisible(h):
                hits.append(h)
        return True

    user32.EnumWindows(EnumProc(cb), 0)
    return hits


hwnd = None
for _ in range(40):
    hits = find(TITLE_SUB)
    if hits:
        hwnd = hits[0]
        break
    time.sleep(0.5)

if hwnd is None:
    print("NOT FOUND")
    for h in find(""):
        pass
    sys.exit(2)

user32.ShowWindow(hwnd, 9)
try:
    user32.SetForegroundWindow(hwnd)
except Exception:
    pass
time.sleep(1.2)
rect = wintypes.RECT()
user32.GetWindowRect(hwnd, ctypes.byref(rect))
l, t, r, b = rect.left, rect.top, rect.right, rect.bottom
img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
img.save(OUT)
print("saved", OUT, img.size)
