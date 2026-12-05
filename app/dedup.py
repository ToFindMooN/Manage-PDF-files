import os
from collections import defaultdict

from send2trash import send2trash

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout,
)

from . import database as db
from .models import fmt_size, fmt_time


class DedupDialog(QDialog):
    files_changed = Signal()

    def __init__(self, files, parent=None):
        super().__init__(parent)
        self.setWindowTitle("重复文件检测")
        self.resize(760, 520)

        groups = defaultdict(list)
        for rec in files:
            md5 = rec.get("md5")
            if md5:
                groups[md5].append(rec)
        dup_groups = [g for g in groups.values() if len(g) > 1]
        dup_groups.sort(key=lambda g: -sum(r.get("size") or 0 for r in g))

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["文件", "位置", "大小", "修改时间"])
        self.tree.header().setStretchLastSection(False)
        for i, w in enumerate((300, 260, 90, 140)):
            self.tree.setColumnWidth(i, w)

        for group in dup_groups:
            total = sum(r.get("size") or 0 for r in group)
            head = QTreeWidgetItem([
                f"内容相同 ×{len(group)} 份 · 共 {fmt_size(total)}（勾选将删除的副本）",
                "", "", "",
            ])
            head.setFlags(Qt.ItemIsEnabled)
            for i, rec in enumerate(group):
                child = QTreeWidgetItem([
                    os.path.basename(rec["path"]),
                    rec["folder"],
                    fmt_size(rec.get("size")),
                    fmt_time(rec.get("mtime")),
                ])
                child.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                child.setCheckState(0, Qt.Unchecked if i == 0 else Qt.Checked)
                child.setData(0, Qt.UserRole, rec)
                head.addChild(child)
            head.setExpanded(True)
            self.tree.addTopLevelItem(head)

        self.summary = QLabel()
        self.summary.setObjectName("muted")
        self.tree.itemChanged.connect(self._update_summary)

        self.delete_btn = QPushButton("删除勾选项（进回收站）")
        self.delete_btn.setObjectName("dangerBtn")
        self.delete_btn.clicked.connect(self._delete_checked)
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)

        btns = QHBoxLayout()
        btns.addWidget(self.summary)
        btns.addStretch()
        btns.addWidget(self.delete_btn)
        btns.addWidget(close_btn)

        lay = QVBoxLayout(self)
        lay.addWidget(self.tree, 1)
        lay.addLayout(btns)
        self._update_summary()

    def _checked_recs(self):
        recs = []
        for i in range(self.tree.topLevelItemCount()):
            head = self.tree.topLevelItem(i)
            for j in range(head.childCount()):
                child = head.child(j)
                if child.checkState(0) == Qt.Checked:
                    rec = child.data(0, Qt.UserRole)
                    if rec:
                        recs.append(rec)
        return recs

    def _update_summary(self, *_):
        recs = self._checked_recs()
        total = sum(r.get("size") or 0 for r in recs)
        self.summary.setText(f"已勾选 {len(recs)} 个副本，可释放 {fmt_size(total)}")

    def _delete_checked(self):
        recs = self._checked_recs()
        if not recs:
            return
        errors = []
        deleted = 0
        for rec in recs:
            try:
                send2trash(rec["path"])
                db.delete_file(rec["id"])
                deleted += 1
            except Exception as e:
                errors.append(f"{rec['path']}: {e}")
        for i in range(self.tree.topLevelItemCount() - 1, -1, -1):
            head = self.tree.topLevelItem(i)
            for j in range(head.childCount() - 1, -1, -1):
                child = head.child(j)
                rec = child.data(0, Qt.UserRole)
                if rec and rec.get("id") in {r["id"] for r in recs}:
                    head.removeChild(child)
            if head.childCount() < 2:
                self.tree.takeTopLevelItem(i)
        self.files_changed.emit()
        self._update_summary()
        if errors:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "部分删除失败", "\n".join(errors[:10]))
