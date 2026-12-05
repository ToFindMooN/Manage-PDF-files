import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
    QMenu, QPushButton, QVBoxLayout, QWidget,
)

from .. import theme
from ..models import MIME_FILES


def _dot_icon(color):
    pm = QPixmap(16, 16)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawEllipse(2, 2, 12, 12)
    p.end()
    return QIcon(pm)


class TagPanel(QWidget):
    tag_clicked = Signal(object)          # tag_id 或 None（取消筛选）
    tag_added = Signal(str)               # name
    tag_deleted = Signal(int)
    tags_dropped = Signal(list, int)      # (paths, tag_id)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._active_tag = None
        self._next_color = 0

        title = QLabel("标签")
        title.setObjectName("sectionTitle")
        self.add_btn = QPushButton("＋")
        self.add_btn.setFixedSize(24, 24)
        self.add_btn.setToolTip("添加标签")
        self.add_btn.clicked.connect(self._add_tag)

        head = QHBoxLayout()
        head.setContentsMargins(6, 0, 6, 0)
        head.addWidget(title)
        head.addStretch()
        head.addWidget(self.add_btn)

        self.list = QListWidget()
        self.list.setObjectName("tagList")
        self.list.setFrameShape(QFrame.NoFrame)
        self.list.setAcceptDrops(True)
        self.list.setDropIndicatorShown(True)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.itemClicked.connect(self._on_item_clicked)
        self.list.customContextMenuRequested.connect(self._on_context_menu)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addLayout(head)
        lay.addWidget(self.list, 1)

    # ---------- 数据刷新 ----------

    def refresh(self, tags, active_tag=None):
        self._active_tag = active_tag
        self.list.blockSignals(True)
        self.list.clear()
        for t in tags:
            item = QListWidgetItem(_dot_icon(t["color"]), f"{t['name']}　{t.get('count', 0)}")
            item.setData(Qt.UserRole, t["id"])
            if active_tag == t["id"]:
                item.setSelected(True)
            self.list.addItem(item)
        self.list.blockSignals(False)

    # ---------- 交互 ----------

    def _on_item_clicked(self, item):
        tag_id = item.data(Qt.UserRole)
        if self._active_tag == tag_id:
            self._active_tag = None
            self.list.clearSelection()
            self.tag_clicked.emit(None)
        else:
            self._active_tag = tag_id
            self.tag_clicked.emit(tag_id)

    def _on_context_menu(self, pos):
        item = self.list.itemAt(pos)
        if item is None:
            return
        menu = QMenu(self)
        del_act = menu.addAction("删除标签")
        act = menu.exec(self.list.mapToGlobal(pos))
        if act == del_act:
            self.tag_deleted.emit(item.data(Qt.UserRole))

    def _add_tag(self):
        name, ok = QInputDialog.getText(self, "添加标签", "标签名称：")
        name = name.strip()
        if ok and name:
            self.tag_added.emit(name)

    # ---------- 拖拽打标签 ----------

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(MIME_FILES) or event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(MIME_FILES) or event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        item = self.list.itemAt(event.position().toPoint())
        if item is None:
            return
        tag_id = item.data(Qt.UserRole)
        mime = event.mimeData()
        paths = []
        if mime.hasFormat(MIME_FILES):
            data = bytes(mime.data(MIME_FILES)).decode("utf-8")
            for entry in json.loads(data):
                if entry.get("path"):
                    paths.append(entry["path"])
        for u in mime.urls():
            if u.isLocalFile():
                paths.append(u.toLocalFile())
        if paths:
            self.tags_dropped.emit(paths, tag_id)
            event.acceptProposedAction()
