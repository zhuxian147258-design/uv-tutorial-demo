import ctypes
import sys
from ctypes import wintypes

user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def windows():
    hits = []

    def cb(h, l):
        n = user32.GetWindowTextLengthW(h)
        if n:
            b = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(h, b, n + 1)
            if user32.IsWindowVisible(h):
                hits.append((h, b.value))
        return True

    user32.EnumWindows(EnumProc(cb), 0)
    return hits


def close(sub):
    n = 0
    for h, t in windows():
        if sub.lower() in t.lower():
            user32.PostMessageW(h, 0x0010, 0, 0)
            n += 1
    return n


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "list"
    if mode == "list":
        for h, t in windows():
            print(h, "::", t)
    else:
        print("closed", close(sys.argv[2]))
