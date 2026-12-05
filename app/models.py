import json
import os
from datetime import datetime

from PySide6.QtCore import (
    QAbstractListModel, QByteArray, QModelIndex, QMimeData, QRect, QSize, Qt,
    QUrl,
)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

from . import theme

MIME_FILES = "application/x-pdfmgr-files"
HEADER_ROLE = Qt.UserRole + 1

try:
    from pypinyin import lazy_pinyin
    _HAS_PINYIN = True
except ImportError:
    lazy_pinyin = None
    _HAS_PINYIN = False

_py_cache = {}


def pinyin_key(s):
    """中文按拼音、英文按字母，用于排序。"""
    s = (s or "").lower()
    if not _HAS_PINYIN:
        return s
    if s not in _py_cache:
        _py_cache[s] = tuple(lazy_pinyin(s, errors="ignore"))
    return _py_cache[s]


def fmt_size(n):
    if n is None:
        return "-"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def fmt_time(ts):
    if not ts:
        return "-"
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def fmt_location(folder):
    """简要位置：'D盘 · 高等数学'（盘符 + 所在文件夹名）"""
    if not folder:
        return ""
    drive, tail = os.path.splitdrive(os.path.normpath(folder))
    label = f"{drive[0].upper()}盘" if drive else ""
    parts = [x for x in tail.split(os.sep) if x]
    if not parts:
        return label
    return f"{label} · {parts[-1]}" if label else parts[-1]


def sort_files(files, key, desc):
    """按 key（'name'/'mtime'/'size'）排序；name 用拼音，时间/大小以名称为次要键（升序）。"""
    if not key:
        return list(files)
    name_key = lambda r: pinyin_key(os.path.basename(r.get("path") or ""))
    if key == "name":
        return sorted(files, key=lambda r: (name_key(r), (r.get("path") or "").lower()),
                      reverse=desc)
    files = sorted(files, key=name_key)
    return sorted(files, key=lambda r: r.get(key) or 0, reverse=desc)


def _mime_for_recs(recs):
    mime = QMimeData()
    urls = [QUrl.fromLocalFile(r["path"]) for r in recs if r.get("path")]
    if urls:
        mime.setUrls(urls)
    payload = json.dumps(
        [{"id": r.get("id"), "path": r.get("path")} for r in recs],
        ensure_ascii=False,
    )
    mime.setData(MIME_FILES, QByteArray(payload.encode("utf-8")))
    return mime


class FileListModel(QAbstractListModel):
    """分组文件列表：行 = ('header', folder, count) 或 ('file', rec)"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.files = []

    def set_rows(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.files = [r[1] for r in rows if r[0] == "file"]
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self.rows)):
            return None
        kind, payload = self.rows[index.row()][:2]
        if kind == "header":
            if role == Qt.DisplayRole:
                return payload
            if role == HEADER_ROLE:
                return payload
            return None
        rec = payload
        if role == Qt.DisplayRole:
            return os.path.basename(rec["path"])
        if role == Qt.ToolTipRole:
            return rec["path"]
        if role == Qt.UserRole:
            return rec
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        if self.rows[index.row()][0] == "header":
            return Qt.ItemIsEnabled
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsDragEnabled

    def mimeData(self, indexes):
        recs = [self.rows[i.row()][1] for i in indexes
                if i.isValid() and self.rows[i.row()][0] == "file"]
        return _mime_for_recs(recs) if recs else None


class FileItemDelegate(QStyledItemDelegate):
    """文件行：文件名（醒目）；分组标题行：盘符+路径（青色盘符）+ 右侧计数"""

    HEADER_H = 26
    FILE_H = 28

    def sizeHint(self, option, index):
        if index.data(HEADER_ROLE):
            return QSize(220, self.HEADER_H)
        return QSize(220, self.FILE_H)

    def paint(self, painter, option, index):
        if index.data(HEADER_ROLE):
            self._paint_header(painter, option, index)
            return
        self._paint_file(painter, option, index)

    # ---------- 分组标题行 ----------

    def _paint_header(self, painter, option, index):
        folder = index.data(HEADER_ROLE) or ""
        count = self._count_for(index)

        painter.save()
        if option.state & QStyle.State_MouseOver:
            painter.fillRect(option.rect, QColor(16, 6, 171, 12))
        painter.fillRect(
            QRect(option.rect.left(), option.rect.bottom(),
                  option.rect.width(), 1), QColor(theme.HAIR))

        rect = option.rect.adjusted(10, 0, -10, -2)
        drive, tail = os.path.splitdrive(os.path.normpath(folder))
        label = f"{drive[0].upper()}盘" if drive else ""
        path_text = tail.lstrip(os.sep) or label

        f = QFont()
        f.setPixelSize(12)
        f.setBold(True)
        painter.setFont(f)
        fm = QFontMetrics(f)

        count_text = str(count)
        count_w = fm.horizontalAdvance(count_text) + 12
        path_rect = QRect(rect.left(), rect.top(), rect.width() - count_w - 8, rect.height())

        painter.setPen(QColor(theme.ACCENT))
        painter.drawText(path_rect, Qt.AlignLeft | Qt.AlignVCenter, label)
        if path_text and label:
            w = fm.horizontalAdvance(label + " · ")
            rest_rect = QRect(path_rect.left() + w, path_rect.top(),
                              path_rect.width() - w, path_rect.height())
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(rest_rect, Qt.AlignLeft | Qt.AlignVCenter,
                             fm.elidedText(path_text, Qt.ElideMiddle, rest_rect.width()))
        elif path_text:
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(path_rect, Qt.AlignLeft | Qt.AlignVCenter, path_text)

        badge = QRect(rect.right() - count_w + 4, rect.top() + 4,
                      count_w - 4, rect.height() - 8)
        painter.setPen(QColor(theme.MUTED))
        f2 = QFont()
        f2.setPixelSize(10)
        painter.setFont(f2)
        painter.drawText(badge, Qt.AlignRight | Qt.AlignVCenter, count_text)
        painter.restore()

    def _count_for(self, index):
        row = index.row()
        model = index.model()
        total = 0
        r = row + 1
        while r < model.rowCount() and model.rows[r][0] == "file":
            total += 1
            r += 1
        return total

    # ---------- 文件行 ----------

    def _paint_file(self, painter, option, index):
        rec = index.data(Qt.UserRole) or {}
        name = index.data(Qt.DisplayRole) or ""

        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        painter.save()

        if opt.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor(theme.SEL_BG))
        elif opt.state & QStyle.State_MouseOver:
            painter.fillRect(option.rect, QColor(16, 6, 171, 12))

        if rec.get("_fav"):
            sf = QFont()
            sf.setPixelSize(12)
            painter.setFont(sf)
            painter.setPen(QColor(theme.ACCENT))
            painter.drawText(QRect(option.rect.left() + 4, option.rect.top(),
                                   16, option.rect.height()),
                             Qt.AlignCenter, "★")

        name_rect = QRect(option.rect.left() + (38 if rec.get("_fav") else 20),
                          option.rect.top(),
                          option.rect.width() - (48 if rec.get("_fav") else 30),
                          option.rect.height())

        painter.setPen(QColor(theme.INK))
        f = QFont()
        f.setPixelSize(13)
        painter.setFont(f)
        painter.drawText(name_rect, Qt.AlignLeft | Qt.AlignVCenter,
                         QFontMetrics(f).elidedText(name, Qt.ElideRight, name_rect.width()))

        painter.restore()
