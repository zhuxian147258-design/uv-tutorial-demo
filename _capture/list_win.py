import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
res = []


def cb(h, l):
    n = user32.GetWindowTextLengthW(h)
    if n:
        b = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(h, b, n + 1)
        t = b.value
        if "ZZTEST" in t or "uv" in t.lower():
            res.append((bool(user32.IsWindowVisible(h)), t))
    return True


user32.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(cb), 0)
for v, t in res:
    print(v, "::", t)
