import ctypes
import sys

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from app import theme
from app.ui.main_window import MainWindow


def _force_light_windows():
    """系统深色模式下，强制本应用（含原生文件对话框）使用浅色"""
    try:
        ctypes.windll.uxtheme.SetPreferredAppMode(3)  # ForceLight
    except Exception:
        pass


def _light_palette():
    """全局浅色调色板：QSS 未覆盖的角落回退到浅色而非系统深色"""
    pal = QPalette()
    for role, color in {
        QPalette.Window: theme.BG,
        QPalette.WindowText: theme.INK,
        QPalette.Base: theme.PAPER,
        QPalette.AlternateBase: "#FFFDF5",
        QPalette.Text: theme.INK,
        QPalette.Button: theme.PAPER,
        QPalette.ButtonText: theme.INK2,
        QPalette.BrightText: "#FFFFFF",
        QPalette.Highlight: theme.SEL_BG,
        QPalette.HighlightedText: theme.INK,
        QPalette.ToolTipBase: theme.PAPER,
        QPalette.ToolTipText: theme.INK,
        QPalette.PlaceholderText: theme.MUTED,
        QPalette.Link: theme.ACCENT,
    }.items():
        pal.setColor(role, QColor(color))
    return pal


def _paint_titlebar(win):
    """标题栏强制浅色，Win11 下标题栏涂成宣纸白"""
    hwnd = int(win.winId())
    try:
        dwm = ctypes.windll.dwmapi
        light = ctypes.c_int(0)
        dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(light),
                                  ctypes.sizeof(light))  # 浅色标题栏
        cream = ctypes.c_int(0x00F9F2E0)  # BGR 宣纸白
        dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cream),
                                  ctypes.sizeof(cream))  # Win11 标题栏颜色
    except Exception:
        pass


def main():
    _force_light_windows()
    app = QApplication(sys.argv)
    app.setApplicationName("PDF 文件管理系统")
    app.setStyle("Fusion")
    app.setPalette(_light_palette())
    app.setStyleSheet(theme.QSS)
    win = MainWindow()
    win.show()
    _paint_titlebar(win)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
