# 浅色主题设计 token（宣纸白底 + 白面板 + 鸢尾蓝强调）

BG = "#F9F2E0"
PAPER = "#FFFFFF"
INK = "#2E2A24"
INK2 = "#4D463C"
MUTED = "#8A8070"
HAIR = "#EDE4CF"
HAIR2 = "#E0D5BC"
ACCENT = "#1006AB"
ACCENT_HOV = "#2415D0"
SEL_BG = "#E4E1F9"
BLUE = "#1006AB"

FONT_SANS = '"Noto Sans SC", "Microsoft YaHei", "PingFang SC", "Inter", sans-serif'
FONT_MONO = '"JetBrains Mono", "Consolas", monospace'

TAG_COLORS = [
    "#1006AB", "#C9971F", "#E5484D", "#7C5CFF",
    "#1FA971", "#E8740C", "#E05AA6", "#2563EB",
]

QSS = f"""
* {{
    font-family: {FONT_SANS};
    font-size: 13px;
    color: {INK};
}}
QMainWindow, QDialog {{
    background: {BG};
}}
QLabel {{
    background: transparent;
}}
QLabel#sectionTitle {{
    color: {MUTED};
    font-size: 11px;
    letter-spacing: 2px;
    padding: 10px 6px 4px 6px;
}}
QLabel#muted {{
    color: {MUTED};
}}
QLabel#infoTitle {{
    color: {INK};
    font-size: 15px;
    font-weight: 600;
}}

/* ---------- 工具栏 ---------- */
QToolBar {{
    background: {BG};
    border: none;
    border-bottom: 1px solid {HAIR};
    padding: 6px 10px;
    spacing: 6px;
}}
QToolBar QToolButton {{
    background: transparent;
    color: {INK2};
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 6px 12px;
}}
QToolBar QToolButton:hover {{
    background: rgba(16, 6, 171, 0.06);
    border-color: rgba(16, 6, 171, 0.4);
    color: {ACCENT};
}}
QToolBar QToolButton:pressed {{
    background: {SEL_BG};
}}
QToolBar QToolButton:checked {{
    background: {SEL_BG};
    border-color: rgba(16, 6, 171, 0.55);
    color: {ACCENT};
}}

/* ---------- 按钮 ---------- */
QPushButton {{
    background: {PAPER};
    color: {INK2};
    border: 1px solid {HAIR2};
    border-radius: 8px;
    padding: 6px 14px;
}}
QPushButton:hover {{
    background: {BG};
    border-color: rgba(16, 6, 171, 0.5);
    color: {ACCENT};
}}
QPushButton:pressed {{
    background: {SEL_BG};
}}
QPushButton:disabled {{
    color: #B0A690;
    border-color: {HAIR};
}}
QPushButton#accentBtn {{
    background: {SEL_BG};
    color: {ACCENT};
    border: 1px solid rgba(16, 6, 171, 0.5);
}}
QPushButton#accentBtn:hover {{
    background: #D5D2F2;
    color: {ACCENT_HOV};
}}
QPushButton#dangerBtn {{
    background: rgba(229, 72, 77, 0.08);
    color: #D64545;
    border: 1px solid rgba(229, 72, 77, 0.4);
}}
QPushButton#dangerBtn:hover {{
    background: rgba(229, 72, 77, 0.16);
}}

/* ---------- 侧栏导航按钮 ---------- */
QPushButton#navBtn {{
    text-align: left;
    padding: 8px 12px;
    border: 1px solid transparent;
    border-radius: 8px;
    color: {INK2};
    background: transparent;
}}
QPushButton#navBtn:hover {{
    background: rgba(16, 6, 171, 0.05);
    color: {INK};
}}
QPushButton#navBtn:checked {{
    background: {SEL_BG};
    border-color: rgba(16, 6, 171, 0.4);
    color: {ACCENT};
}}

/* ---------- 输入框 / 下拉框 ---------- */
QLineEdit {{
    background: {PAPER};
    border: 1px solid {HAIR2};
    border-radius: 999px;
    padding: 5px 14px;
    color: {INK};
    selection-background-color: rgba(16, 6, 171, 0.25);
}}
QLineEdit:focus {{
    border-color: rgba(16, 6, 171, 0.7);
}}
QComboBox {{
    background: {PAPER};
    border: 1px solid {HAIR2};
    border-radius: 8px;
    padding: 5px 26px 5px 10px;
    color: {INK2};
}}
QComboBox:hover {{
    border-color: rgba(16, 6, 171, 0.5);
}}
QComboBox:focus {{
    border-color: rgba(16, 6, 171, 0.7);
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background: {PAPER};
    border: 1px solid {HAIR2};
    border-radius: 8px;
    selection-background-color: {SEL_BG};
    selection-color: {ACCENT};
    outline: none;
    padding: 4px;
}}

/* ---------- 视图（列表/表格/树） ---------- */
QListView, QTableView, QTreeView, QListWidget, QTableWidget, QTreeWidget {{
    background: {PAPER};
    border: 1px solid {HAIR};
    border-radius: 12px;
    alternate-background-color: #FFFDF5;
    outline: none;
}}
QListView::item, QTreeView::item, QListWidget::item, QTreeWidget::item, QTableWidget::item {{
    padding: 4px;
    border-radius: 8px;
    border: 1px solid transparent;
}}
QListView::item:hover, QTreeView::item:hover, QListWidget::item:hover,
QTreeWidget::item:hover, QTableWidget::item:hover {{
    background: rgba(16, 6, 171, 0.05);
}}
QListView::item:selected, QTreeView::item:selected, QListWidget::item:selected,
QTreeWidget::item:selected, QTableWidget::item:selected {{
    background: {SEL_BG};
    border-color: rgba(16, 6, 171, 0.5);
    color: {INK};
}}
QHeaderView::section {{
    background: {PAPER};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {HAIR};
    border-radius: 0;
    padding: 6px 8px;
    font-size: 12px;
}}
QTableView {{
    gridline-color: {HAIR};
}}
QTreeView::branch {{
    background: transparent;
}}

/* ---------- 滚动条 ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #D8CDB2;
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: #C2B48F;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: #D8CDB2;
    border-radius: 4px;
    min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{
    background: #C2B48F;
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0;
    width: 0;
}}
QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
}}

/* ---------- 菜单 ---------- */
QMenu {{
    background: {PAPER};
    border: 1px solid {HAIR2};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 24px 7px 12px;
    border-radius: 6px;
    color: {INK2};
}}
QMenu::item:selected {{
    background: {SEL_BG};
    color: {ACCENT};
}}
QMenu::item:disabled {{
    color: #B0A690;
}}
QMenu::separator {{
    height: 1px;
    background: {HAIR};
    margin: 5px 8px;
}}

/* ---------- 分割器 / 滚动区 / 状态栏 ---------- */
QSplitter {{
    background: {BG};
}}
QSplitter::handle {{
    background: transparent;
    width: 6px;
    height: 6px;
}}
QSplitter::handle:hover {{
    background: rgba(16, 6, 171, 0.15);
}}
QScrollArea {{
    border: none;
    background: {PAPER};
}}
QWidget#sidebar, QWidget#previewPanel {{
    background: {PAPER};
}}
QStatusBar {{
    background: {BG};
    color: {MUTED};
    border-top: 1px solid {HAIR};
}}
QStatusBar QLabel {{
    color: {MUTED};
    padding: 0 6px;
}}

/* ---------- 进度条 ---------- */
QProgressBar {{
    background: {PAPER};
    border: 1px solid {HAIR2};
    border-radius: 4px;
    height: 10px;
    max-width: 160px;
    text-align: center;
    color: {MUTED};
    font-size: 10px;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 3px;
}}

/* ---------- 提示 ---------- */
QToolTip {{
    background: {PAPER};
    color: {INK};
    border: 1px solid {HAIR2};
    border-radius: 6px;
    padding: 4px 8px;
}}

/* ---------- 消息框 ---------- */
QMessageBox {{
    background: {BG};
}}
QMessageBox QLabel {{
    color: {INK2};
}}
"""
