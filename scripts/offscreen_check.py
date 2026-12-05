"""离屏渲染检查：全新 MainWindow 未选中文件时预览区颜色"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication

import main as main_mod
from app.ui.main_window import MainWindow

app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setPalette(main_mod._light_palette())
app.setStyleSheet(__import__("app.theme", fromlist=["QSS"]).QSS)

win = MainWindow()
win.resize(1440, 900)
win.show()
for _ in range(5):
    app.processEvents()

pm = win.grab()
shots_dir = Path(__file__).resolve().parent / "shots"
shots_dir.mkdir(exist_ok=True)
pm.save(str(shots_dir / "offscreen.png"))
img = pm.toImage()

def lum(c):
    r, g, b = (c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF
    return 0.299 * r + 0.587 * g + 0.114 * b

from collections import Counter
# 预览区（相对窗口：x 1120-1440, y 80-880）
cnt = Counter()
for y in range(80, 880, 2):
    for x in range(1120, 1440, 2):
        l = lum(img.pixel(x, y))
        if l < 30: cnt["<30 黑"] += 1
        elif l < 200: cnt["30-200 中"] += 1
        else: cnt[">200 亮"] += 1
total = sum(cnt.values()) or 1
print("离屏渲染 预览区:", {k: f"{v}({v*100//total}%)" for k, v in cnt.items()})

for x, y in [(1150, 150), (1300, 300), (1300, 600), (1400, 850)]:
    c = img.pixel(x, y)
    print(f"  ({x},{y}) = #{(c>>16)&0xFF:02X}{(c>>8)&0xFF:02X}{c&0xFF:02X} 亮度{lum(c):.0f}")

# 左栏对照
cnt2 = Counter()
for y in range(80, 880, 2):
    for x in range(10, 235, 2):
        l = lum(img.pixel(x, y))
        if l < 30: cnt2["<30"] += 1
        elif l < 200: cnt2["30-200"] += 1
        else: cnt2[">200"] += 1
print("离屏渲染 左栏:", dict(cnt2))
