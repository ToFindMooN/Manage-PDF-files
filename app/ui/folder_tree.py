import os

try:
    import pymupdf as fitz
except ImportError:
    import fitz

from PySide6.QtCore import QDir, QItemSelectionModel, QModelIndex, Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QFileSystemModel, QInputDialog, QMenu, QMessageBox, QTreeView,
)

from .rename_dialog import INVALID_CHARS


def drive_display_name(path):
    """盘符根路径的显示名：'C:/' -> 'C盘'，其他返回 None"""
    p = path.replace("\\", "/")
    if len(p) == 3 and p[1:3] == ":/":
        return f"{p[0].upper()}盘"
    return None


def create_blank_pdf(path):
    """新建一页空白 PDF"""
    doc = fitz.open()
    try:
        doc.new_page()
        doc.save(path)
    finally:
        doc.close()


class DriveFsModel(QFileSystemModel):
    """顶层盘符显示为 C盘 / D盘 / E盘"""

    def data(self, index, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and index.isValid() and not index.parent().isValid():
            name = drive_display_name(self.filePath(index))
            if name:
                return name
        return super().data(index, role)


class FolderTreeView(QTreeView):
    dir_selected = Signal(str)
    files_dropped = Signal(list, str)  # (paths, target_dir)
    file_created = Signal(str)         # 新建空白 PDF 的路径

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = DriveFsModel(self)
        self._model.setFilter(QDir.AllDirs | QDir.NoDotAndDotDot)
        self._model.setRootPath("")
        self.setModel(self._model)
        self.setHeaderHidden(True)
        for col in range(1, 4):
            self.hideColumn(col)
        self.setAnimated(True)
        self.setDragEnabled(False)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setExpandsOnDoubleClick(True)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_menu)
        self.expandToDepth(0)
        self.clicked.connect(self._on_clicked)

    def _on_clicked(self, index):
        path = self._model.filePath(index)
        if os.path.isdir(path):
            self.dir_selected.emit(path)

    def reveal_folder(self, path):
        """逐级展开目录树并选中目标目录（定位文件所在位置）"""
        path = os.path.normcase(os.path.normpath(path))
        parts = [p for p in path.split(os.sep) if p]
        if not parts:
            return
        index = QModelIndex()
        built = ""
        for i, part in enumerate(parts):
            want = part + os.sep if i == 0 else os.path.join(built, part)
            built = want
            self._model.fetchMore(index)
            self._wait_populated(index)
            found = None
            for row in range(self._model.rowCount(index)):
                child = self._model.index(row, 0, index)
                if os.path.normcase(os.path.normpath(self._model.filePath(child))) == want:
                    found = child
                    break
            if found is None:
                return
            self.expand(found)
            index = found
        self.setCurrentIndex(index)
        self.selectionModel().select(index, QItemSelectionModel.ClearAndSelect)
        self.scrollTo(index)

    def _wait_populated(self, index, max_wait=100):
        """等待 QFileSystemModel 异步加载完某目录（目标路径存在，故子项数应 > 0）"""
        for _ in range(max_wait):
            if self._model.rowCount(index) > 0:
                return True
            QApplication.processEvents()
            QThread.msleep(5)
        return self._model.rowCount(index) > 0

    # ---------- 右键菜单：新建 ----------

    def _show_menu(self, pos):
        index = self.indexAt(pos)
        path = self._model.filePath(index) if index.isValid() else None
        if not path or not os.path.isdir(path):
            return

        menu = QMenu(self)
        new_folder_act = menu.addAction("新建文件夹")
        new_pdf_act = menu.addAction("新建空白 PDF")
        chosen = menu.exec(self.viewport().mapToGlobal(pos))

        if chosen == new_folder_act:
            self._create_folder(path)
        elif chosen == new_pdf_act:
            self._create_pdf(path)

    def _create_folder(self, parent_dir):
        name, ok = QInputDialog.getText(self, "新建文件夹", "文件夹名称：")
        if not ok or not name.strip():
            return
        name = name.strip()
        if any(c in name for c in INVALID_CHARS):
            QMessageBox.warning(self, "新建失败", "文件夹名不能包含字符 \\ / : * ? \" < > |")
            return
        target = os.path.join(parent_dir, name)
        try:
            os.makedirs(target, exist_ok=True)
        except OSError as e:
            QMessageBox.warning(self, "新建失败", str(e))

    def _create_pdf(self, parent_dir):
        name, ok = QInputDialog.getText(self, "新建空白 PDF", "文件名（不含扩展名）：")
        if not ok or not name.strip():
            return
        name = name.strip()
        if any(c in name for c in INVALID_CHARS):
            QMessageBox.warning(self, "新建失败", "文件名不能包含字符 \\ / : * ? \" < > |")
            return
        target = os.path.join(parent_dir, name + ".pdf")
        if os.path.exists(target):
            QMessageBox.warning(self, "新建失败", f"文件已存在：{target}")
            return
        try:
            create_blank_pdf(target)
        except Exception as e:
            QMessageBox.warning(self, "新建失败", str(e))
            return
        self.file_created.emit(target)

    def _target_dir(self, pos):
        index = self.indexAt(pos)
        if not index.isValid():
            return None
        path = self._model.filePath(index)
        if not os.path.isdir(path):
            path = os.path.dirname(path)
        return path if os.path.isdir(path) else None

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls() and self._target_dir(event.position().toPoint()):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        target = self._target_dir(event.position().toPoint())
        urls = event.mimeData().urls()
        paths = [u.toLocalFile() for u in urls if u.isLocalFile()]
        if target and paths:
            self.files_dropped.emit(paths, target)
            event.acceptProposedAction()
        else:
            super().dropEvent(event)
