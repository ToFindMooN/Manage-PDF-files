import os
import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from .. import database as db

INVALID_CHARS = set('\\/:*?"<>|')


def _resolve(template, rec, index):
    ext = os.path.splitext(rec["path"])[1]
    mapping = {
        "name": rec.get("name") or "",
        "title": rec.get("title") or rec.get("name") or "",
        "author": rec.get("author") or "",
        "year": rec.get("year") or "",
        "pages": str(rec.get("pages")) if rec.get("pages") else "",
        "index": str(index + 1),
    }
    try:
        new_stem = template.format(**mapping)
    except (KeyError, ValueError, IndexError):
        new_stem = template
    new_stem = new_stem.strip().rstrip(".")
    if not new_stem:
        new_stem = rec.get("name") or "未命名"
    return new_stem + ext


class RenameDialog(QDialog):
    files_changed = Signal()

    def __init__(self, files, parent=None):
        super().__init__(parent)
        self.files = files
        self.setWindowTitle(f"批量重命名（{len(files)} 个文件）")
        self.resize(720, 480)

        self.template_edit = QLineEdit("{name}")
        self.template_edit.textChanged.connect(self._refresh_preview)
        hint = QLabel("可用占位符：{name}文件名　{title}标题　{author}作者　{year}年份　{pages}页数　{index}序号")
        hint.setObjectName("muted")

        top = QHBoxLayout()
        top.addWidget(QLabel("模板："))
        top.addWidget(self.template_edit, 1)

        self.table = QTableWidget(len(files), 2)
        self.table.setHorizontalHeaderLabels(["原文件名", "新文件名"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 300)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)

        self.warn_label = QLabel()
        self.warn_label.setStyleSheet("color:#D64545;")
        self.warn_label.setWordWrap(True)

        self.apply_btn = QPushButton("执行重命名")
        self.apply_btn.setObjectName("accentBtn")
        self.apply_btn.clicked.connect(self._apply)
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)

        btns = QHBoxLayout()
        btns.addWidget(self.warn_label, 1)
        btns.addWidget(self.apply_btn)
        btns.addWidget(cancel_btn)

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(hint)
        lay.addWidget(self.table, 1)
        lay.addLayout(btns)

        self._refresh_preview()

    def _compute(self):
        """返回 [(rec, old, new, ok, reason)]"""
        results = []
        targets = {}
        for i, rec in enumerate(self.files):
            old = os.path.basename(rec["path"])
            new = _resolve(self.template_edit.text(), rec, i)
            ok, reason = True, ""
            if any(c in new for c in INVALID_CHARS):
                ok, reason = False, "包含非法字符"
            elif os.path.basename(new).lower() != old.lower() and os.path.exists(
                    os.path.join(rec["folder"], new)):
                ok, reason = False, "与现有文件重名"
            key = os.path.join(rec["folder"], new).lower()
            if key in targets:
                ok, reason = False, "重命名结果互相冲突"
            targets[key] = True
            results.append((rec, old, new, ok, reason))
        return results

    def _refresh_preview(self, *_):
        results = self._compute()
        red = QColor("#D64545")
        for row, (rec, old, new, ok, reason) in enumerate(results):
            old_item = QTableWidgetItem(old)
            new_item = QTableWidgetItem(new + ("" if ok else f"　（{reason}）"))
            if not ok:
                new_item.setForeground(red)
            self.table.setItem(row, 0, old_item)
            self.table.setItem(row, 1, new_item)
        bad = [r for r in results if not r[3]]
        self.apply_btn.setEnabled(not bad)
        self.warn_label.setText(f"{len(bad)} 个文件无法重命名" if bad else "")

    def _apply(self):
        results = self._compute()
        bad = [r for r in results if not r[3]]
        if bad:
            QMessageBox.warning(self, "无法执行", f"有 {len(bad)} 个文件存在冲突或非法字符，请调整模板")
            return
        errors = []
        for rec, old, new, ok, reason in results:
            src = rec["path"]
            dst = os.path.join(rec["folder"], new)
            try:
                if src.lower() != dst.lower():
                    os.rename(src, dst)
                db.update_file_path(rec["id"], dst)
            except Exception as e:
                errors.append(f"{old}: {e}")
        self.files_changed.emit()
        if errors:
            QMessageBox.warning(self, "部分失败", "\n".join(errors[:10]))
        else:
            self.accept()
