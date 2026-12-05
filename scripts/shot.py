"""抓取应用窗口截图（临时最小化遮挡窗口，随后恢复）"""
import ctypes
import sys
import time
from ctypes import wintypes

try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
SW_MINIMIZE, SW_RESTORE, SW_SHOW = 6, 9, 5

def title_of(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value

def rect_of(hwnd):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r

app_hwnd = None
all_wins = []
@ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
def enum_proc(hwnd, lparam):
    global app_hwnd
    if user32.IsWindowVisible(hwnd):
        t = title_of(hwnd)
        r = rect_of(hwnd)
        if r.right - r.left > 50 and r.bottom - r.top > 50:
            all_wins.append((hwnd, t, r))
        if "文件管理" in t:
            app_hwnd = hwnd
    return True
user32.EnumWindows(enum_proc, 0)

if not app_hwnd:
    print("ERROR: app window not found")
    sys.exit(1)

if user32.IsIconic(app_hwnd):
    user32.ShowWindow(app_hwnd, SW_RESTORE)
    time.sleep(0.8)

app = rect_of(app_hwnd)
w, h = app.right - app.left, app.bottom - app.top

minimized = []
for hwnd, t, r in all_wins:
    if hwnd == app_hwnd:
        continue
    if not (r.right <= app.left or r.left >= app.right or
            r.bottom <= app.top or r.top >= app.bottom):
        user32.ShowWindow(hwnd, SW_MINIMIZE)
        minimized.append(t)
time.sleep(1.0)
user32.ShowWindow(app_hwnd, SW_SHOW)
user32.SetForegroundWindow(app_hwnd)
time.sleep(0.5)

hdc_screen = user32.GetDC(0)
hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
hbmp = gdi32.CreateCompatibleBitmap(hdc_screen, w, h)
gdi32.SelectObject(hdc_mem, hbmp)
gdi32.BitBlt(hdc_mem, 0, 0, w, h, hdc_screen, app.left, app.top, 0x00CC0020)

class BMIH(ctypes.Structure):
    _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32),
                ("biHeight", ctypes.c_int32), ("biPlanes", ctypes.c_uint16),
                ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_int32),
                ("biYPelsPerMeter", ctypes.c_int32), ("biClrUsed", ctypes.c_uint32),
                ("biClrImportant", ctypes.c_uint32)]

bmi = BMIH()
bmi.biSize = ctypes.sizeof(BMIH)
bmi.biWidth, bmi.biHeight, bmi.biPlanes, bmi.biBitCount = w, -h, 1, 32
buf = ctypes.create_string_buffer(w * h * 4)
gdi32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), 0)

from pathlib import Path
from PySide6.QtGui import QImage
img = QImage(bytes(buf), w, h, QImage.Format_RGB32)
shots_dir = Path(__file__).resolve().parent / "shots"
shots_dir.mkdir(exist_ok=True)
out = str(shots_dir / (sys.argv[1] if len(sys.argv) > 1 else "shot"))
img.save(out + ".png")
img2 = img.convertToFormat(QImage.Format_RGB888).scaled(w // 2, h // 2)
img2.save(out + ".jpg", "JPEG", 80)

for t in minimized:
    pass
for hwnd, t, r in all_wins:
    pass
# 恢复（按原 z 序）
for hwnd, t, r in reversed(all_wins):
    if hwnd != app_hwnd and t in minimized:
        user32.ShowWindow(hwnd, SW_RESTORE)

print(f"saved {out}.png ({w}x{h}), minimized {len(minimized)} windows, restored")
