import os
import shutil

from send2trash import send2trash

from PySide6.QtCore import Qt, QSize, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFileDialog, QInputDialog,
    QLabel, QLineEdit, QListView, QMainWindow, QMenu, QMessageBox,
    QProgressBar, QPushButton, QSplitter, QToolBar, QToolButton, QVBoxLayout,
    QWidget,
)

from .. import database as db, scanner, theme
from ..dedup import DedupDialog
from ..models import (
    HEADER_ROLE, FileItemDelegate, FileListModel, pinyin_key, sort_files,
)
from ..preview import PreviewPanel
from ..scanner import ScanWorker
from .folder_tree import FolderTreeView
from .rename_dialog import INVALID_CHARS, RenameDialog
from .tag_panel import TagPanel


def _unique_dest(target_dir, filename):
    stem, ext = os.path.splitext(filename)
    dest = os.path.join(target_dir, filename)
    i = 1
    while os.path.exists(dest):
        dest = os.path.join(target_dir, f"{stem} ({i}){ext}")
        i += 1
    return dest


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF 文件管理系统")
        self.resize(1440, 900)

        self.all_files = []
        self.tags_map = {}
        self.folder_filter = None
        self.tag_filter = None
        self.sort_desc = False
        self._worker = None
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(300)
        self._refresh_timer.timeout.connect(self.apply_filter)

        self.favorite_ids = set()
        self._build_toolbar()
        self._build_sidebar()
        self._build_views()
        self._build_statusbar()
        self.favorite_filter = False

        central = QSplitter(Qt.Horizontal)
        central.addWidget(self.sidebar)
        central.addWidget(self.file_view)
        central.addWidget(self.preview)
        central.setStretchFactor(0, 0)
        central.setStretchFactor(1, 1)
        central.setStretchFactor(2, 0)
        central.setSizes([240, 880, 340])
        central.setChildrenCollapsible(False)
        self.setCentralWidget(central)

        self.refresh_data()
        QTimer.singleShot(500, self.start_scan)

    # ---------- 界面构建 ----------

    def _build_toolbar(self):
        tb = QToolBar()
        tb.setMovable(False)
        tb.setIconSize(QSize(16, 16))
        self.addToolBar(tb)

        self.scan_action = QAction("重新扫描", self)
        self.scan_action.triggered.connect(self.start_scan)
        tb.addAction(self.scan_action)

        tb.addSeparator()

        rename_action = QAction("批量重命名", self)
        rename_action.triggered.connect(self._rename_selected)
        tb.addAction(rename_action)

        dedup_action = QAction("重复检测", self)
        dedup_action.triggered.connect(self._open_dedup)
        tb.addAction(dedup_action)

        self.sort_combo = QComboBox()
        self.sort_combo.addItem("名称", "name")
        self.sort_combo.addItem("修改时间", "mtime")
        self.sort_combo.addItem("大小", "size")
        self.sort_combo.addItem("默认顺序", None)
        self.sort_combo.setFixedWidth(92)
        self.sort_combo.setToolTip("组内排序方式")
        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        tb.addWidget(self.sort_combo)

        self.sort_dir_btn = QToolButton()
        self.sort_dir_btn.setToolTip("切换升降序")
        self.sort_dir_btn.clicked.connect(self._on_sort_dir_toggled)
        tb.addWidget(self.sort_dir_btn)
        self._update_sort_dir_btn()

        spacer = QWidget()
        spacer.setSizePolicy(spacer.sizePolicy().horizontalPolicy().Expanding,
                             spacer.sizePolicy().verticalPolicy().Preferred)
        tb.addWidget(spacer)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索文件名 / 标题 / 作者…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.setFixedWidth(260)
        self.search_edit.textChanged.connect(self._on_search)
        tb.addWidget(self.search_edit)

    def _build_sidebar(self):
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        lay = QVBoxLayout(self.sidebar)
        lay.setContentsMargins(8, 8, 4, 8)
        lay.setSpacing(4)

        self.all_btn = QPushButton("全部文件")
        self.all_btn.setObjectName("navBtn")
        self.all_btn.setCheckable(True)
        self.all_btn.setChecked(True)
        self.all_btn.clicked.connect(self._show_all)

        self.fav_btn = QPushButton("收藏")
        self.fav_btn.setObjectName("navBtn")
        self.fav_btn.setCheckable(True)
        self.fav_btn.clicked.connect(self._on_fav_toggled)

        folder_title = QLabel("文件夹")
        folder_title.setObjectName("sectionTitle")
        folder_title.setObjectName("sectionTitle")

        self.folder_tree = FolderTreeView()
        self.folder_tree.dir_selected.connect(self._on_folder_selected)
        self.folder_tree.files_dropped.connect(self._on_files_dropped)
        self.folder_tree.file_created.connect(self._on_file_created)

        self.tag_panel = TagPanel()
        self.tag_panel.tag_clicked.connect(self._on_tag_clicked)
        self.tag_panel.tag_added.connect(self._on_tag_added)
        self.tag_panel.tag_deleted.connect(self._on_tag_deleted)
        self.tag_panel.tags_dropped.connect(self._on_tags_dropped)

        self.dup_btn = QPushButton("重复文件")
        self.dup_btn.setObjectName("navBtn")
        self.dup_btn.clicked.connect(self._open_dedup)

        lay.addWidget(self.all_btn)
        lay.addWidget(self.fav_btn)
        lay.addWidget(folder_title)
        lay.addWidget(self.folder_tree, 3)
        lay.addWidget(self.tag_panel, 2)
        lay.addWidget(self.dup_btn)

    def _build_views(self):
        self.file_model = FileListModel(self)

        self.file_view = QListView()
        self.file_view.setModel(self.file_model)
        self.file_view.setItemDelegate(FileItemDelegate(self.file_view))
        self.file_view.setUniformItemSizes(True)
        self.file_view.setSpacing(2)
        self.file_view.setDragEnabled(True)
        self.file_view.setDragDropMode(QAbstractItemView.DragOnly)
        self.file_view.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.file_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.file_view.customContextMenuRequested.connect(
            lambda pos: self._show_menu(self.file_view, pos))
        self.file_view.doubleClicked.connect(self._on_double_click)
        self.file_view.clicked.connect(self._on_item_clicked)
        self.file_view.selectionModel().currentChanged.connect(
            lambda cur, prev: self._on_current(cur))

        self.preview = PreviewPanel()
        self.preview.open_requested.connect(lambda p: os.startfile(p))

    def _build_statusbar(self):
        sb = self.statusBar()
        self.scan_label = QLabel()
        self.scan_bar = QProgressBar()
        self.scan_bar.setRange(0, 0)
        self.scan_label.hide()
        self.scan_bar.hide()
        self.counts_label = QLabel()
        sb.addWidget(self.scan_label)
        sb.addWidget(self.scan_bar)
        sb.addPermanentWidget(self.counts_label)

    # ---------- 数据与过滤 ----------

    def refresh_data(self):
        self.all_files = db.get_all_files()
        self.tags_map = db.get_file_tags_map()
        self.favorite_ids = db.get_favorite_ids()
        self.apply_filter()
        self._refresh_tags()

    def apply_filter(self):
        folder = os.path.normpath(self.folder_filter).lower() if self.folder_filter else None
        tag = self.tag_filter
        text = self.search_edit.text().strip().lower() if self.search_edit.text() else ""

        visible = []
        for rec in self.all_files:
            if folder:
                p = os.path.normpath(rec["folder"]).lower()
                if not (p == folder or p.startswith(folder + os.sep)):
                    continue
            if self.favorite_filter and rec["id"] not in self.favorite_ids:
                continue
            if tag is not None:
                if not any(t[0] == tag for t in self.tags_map.get(rec["id"], [])):
                    continue
            if text:
                hay = " ".join([
                    rec.get("name") or "",
                    rec.get("title") or "",
                    rec.get("author") or "",
                ]).lower()
                if text not in hay:
                    continue
            rec["_tags"] = self.tags_map.get(rec["id"], [])
            rec["_fav"] = rec["id"] in self.favorite_ids
            visible.append(rec)

        sort_key = self.sort_combo.currentData()
        groups = {}
        for rec in visible:
            groups.setdefault(rec["folder"] or "", []).append(rec)
        rows = []
        for f in sorted(groups, key=pinyin_key):
            recs = sort_files(groups[f], sort_key, self.sort_desc)
            rows.append(("header", f, len(recs)))
            rows.extend(("file", r) for r in recs)
        self.file_model.set_rows(rows)

        pdf_n = sum(1 for r in self.all_files if r["ftype"] == "pdf")
        word_n = len(self.all_files) - pdf_n
        self.counts_label.setText(
            f"共 {len(self.all_files)} 个文件（PDF {pdf_n} · Word {word_n}）　当前显示 {len(visible)} 个")
        self.all_btn.setChecked(not folder and tag is None and not self.favorite_filter)
        self.fav_btn.setChecked(self.favorite_filter)

    def _refresh_tags(self):
        tags = db.get_tags()
        for t in tags:
            t["count"] = sum(1 for v in self.tags_map.values() if any(x[0] == t["id"] for x in v))
        self.tag_panel.refresh(tags, self.tag_filter)

    # ---------- 视图交互 ----------

    def _on_search(self, _):
        if not self._refresh_timer.isActive():
            self._refresh_timer.start()

    def _on_sort_changed(self, _):
        key = self.sort_combo.currentData()
        self.sort_desc = key in ("mtime", "size")
        self._update_sort_dir_btn()
        self.apply_filter()

    def _on_sort_dir_toggled(self):
        self.sort_desc = not self.sort_desc
        self._update_sort_dir_btn()
        self.apply_filter()

    def _update_sort_dir_btn(self):
        self.sort_dir_btn.setText("↓" if self.sort_desc else "↑")

    def _on_item_clicked(self, index):
        folder = index.data(HEADER_ROLE)
        if folder:
            self._on_folder_selected(folder)

    def _on_current(self, current):
        if not current.isValid():
            return
        rec = current.data(Qt.UserRole)
        if rec:
            self.preview.show_file(rec)
            if self.folder_filter is None:
                self.folder_tree.reveal_folder(rec["folder"])

    def _on_double_click(self, index):
        rec = index.data(Qt.UserRole)
        if rec:
            os.startfile(rec["path"])

    def _selected_recs(self, view):
        recs = []
        seen = set()
        for idx in view.selectionModel().selectedIndexes():
            if idx.column() != 0:
                continue
            rec = idx.data(Qt.UserRole)
            if rec and rec.get("id") not in seen:
                seen.add(rec["id"])
                recs.append(rec)
        return recs

    def _show_menu(self, view, pos):
        recs = self._selected_recs(view)
        clicked = view.indexAt(pos)
        if clicked.isValid():
            rec = clicked.data(Qt.UserRole)
            if rec and rec["id"] not in {r["id"] for r in recs}:
                recs = [rec]
        if not recs:
            return

        menu = QMenu(self)
        single = len(recs) == 1
        open_act = menu.addAction("打开")
        folder_act = menu.addAction("打开所在文件夹")
        menu.addSeparator()
        one_rename_act = menu.addAction("重命名…")
        copy_act = menu.addAction("复制到文件夹…")
        copy_path_act = menu.addAction("复制路径")
        menu.addSeparator()
        fav_act = menu.addAction("收藏") if any(
            r["id"] not in self.favorite_ids for r in recs) else None
        unfav_act = menu.addAction("取消收藏") if any(
            r["id"] in self.favorite_ids for r in recs) else None
        menu.addSeparator()

        tag_menu = menu.addMenu("设置标签")
        tags = db.get_tags()
        current_ids = {t[0] for t in self.tags_map.get(recs[0]["id"], [])}
        for t in tags:
            act = tag_menu.addAction(t["name"])
            act.setCheckable(True)
            act.setChecked(t["id"] in current_ids)
            act.toggled.connect(
                lambda on, tid=t["id"]: self._toggle_tag(recs, tid, on))
        if not tags:
            tag_menu.addAction("（暂无标签，去左侧添加）").setEnabled(False)

        menu.addSeparator()
        move_act = menu.addAction("移动到文件夹…")
        rename_act = menu.addAction("批量重命名…")
        menu.addSeparator()
        del_act = menu.addAction("删除（回收站）")

        chosen = menu.exec(view.viewport().mapToGlobal(pos))
        if chosen == open_act and single:
            os.startfile(recs[0]["path"])
        elif chosen == folder_act and single:
            QDesktopServices.openUrl(QUrl.fromLocalFile(recs[0]["folder"]))
        elif chosen == one_rename_act and single:
            self._rename_one_dialog(recs[0])
        elif chosen == copy_act:
            target = QFileDialog.getExistingDirectory(self, "选择复制目标文件夹")
            if target:
                self._copy_files(recs, target)
        elif chosen == copy_path_act:
            QApplication.clipboard().setText("\n".join(r["path"] for r in recs))
        elif fav_act and chosen == fav_act:
            self._set_favorites(recs, True)
        elif unfav_act and chosen == unfav_act:
            self._set_favorites(recs, False)
        elif chosen == move_act:
            target = QFileDialog.getExistingDirectory(self, "选择目标文件夹")
            if target:
                self._move_files(recs, target)
        elif chosen == rename_act:
            self._open_rename(recs)
        elif chosen == del_act:
            self._delete_files(recs)

    # ---------- 左侧导航事件 ----------

    def _show_all(self):
        self.folder_filter = None
        self.tag_filter = None
        self.favorite_filter = False
        self.tag_panel.refresh(db.get_tags(), None)
        self.apply_filter()

    def _on_fav_toggled(self, checked):
        self.favorite_filter = checked
        if checked:
            self.folder_filter = None
            self.tag_filter = None
            self.tag_panel.refresh(db.get_tags(), None)
        self.apply_filter()

    def _on_folder_selected(self, path):
        self.folder_filter = path
        self.favorite_filter = False
        self.apply_filter()

    def _on_files_dropped(self, paths, target_dir):
        self._move_files_by_paths(paths, target_dir)

    def _on_tag_clicked(self, tag_id):
        self.tag_filter = tag_id
        self.favorite_filter = False
        self.apply_filter()

    def _on_tag_added(self, name):
        color = theme.TAG_COLORS[len(db.get_tags()) % len(theme.TAG_COLORS)]
        if db.add_tag(name, color) is None:
            QMessageBox.warning(self, "添加失败", f"标签「{name}」已存在")
        self.refresh_data()

    def _on_tag_deleted(self, tag_id):
        if QMessageBox.question(self, "删除标签", "删除标签不会删除文件，确定吗？") != QMessageBox.Yes:
            return
        db.delete_tag(tag_id)
        if self.tag_filter == tag_id:
            self.tag_filter = None
        self.refresh_data()

    def _on_tags_dropped(self, paths, tag_id):
        self._toggle_tag(self._recs_by_paths(paths), tag_id, True)

    def _toggle_tag(self, recs, tag_id, on):
        ids = [r["id"] for r in recs if r.get("id")]
        if not ids:
            return
        if on:
            db.add_tag_to_files(ids, tag_id)
        else:
            db.remove_tag_from_files(ids, tag_id)
        self.refresh_data()

    def _set_favorites(self, recs, on):
        ids = [r["id"] for r in recs if r.get("id")]
        if not ids:
            return
        for i in ids:
            if on:
                db.add_favorite(i)
            else:
                db.remove_favorite(i)
        self.refresh_data()

    # ---------- 文件操作 ----------

    def _recs_by_paths(self, paths):
        id_map = db.get_file_ids_map()
        recs = []
        for p in paths:
            fid = id_map.get(p)
            if fid is not None:
                recs.append({"id": fid, "path": p, "folder": os.path.dirname(p)})
        return recs

    def _move_files_by_paths(self, paths, target_dir):
        self._move_files(self._recs_by_paths(paths), target_dir)

    def _move_files(self, recs, target_dir):
        errors = []
        for rec in recs:
            src = rec["path"]
            if os.path.dirname(src) == target_dir:
                continue
            if not os.path.exists(src):
                errors.append(f"{src}: 文件不存在")
                continue
            dest = _unique_dest(target_dir, os.path.basename(src))
            try:
                shutil.move(src, dest)
                if rec.get("id"):
                    db.update_file_path(rec["id"], dest)
            except Exception as e:
                errors.append(f"{src}: {e}")
        self.refresh_data()
        if errors:
            QMessageBox.warning(self, "部分移动失败", "\n".join(errors[:10]))

    def _copy_files(self, recs, target_dir):
        errors = []
        for rec in recs:
            src = rec["path"]
            if not os.path.exists(src):
                errors.append(f"{src}: 文件不存在")
                continue
            dest = _unique_dest(target_dir, os.path.basename(src))
            try:
                shutil.copy2(src, dest)
                st = os.stat(dest)
                new_rec = scanner.process_file(
                    dest, os.path.splitext(dest)[1].lower(), st)
                new_rec["id"] = db.upsert_file(new_rec)
            except Exception as e:
                errors.append(f"{src}: {e}")
        self.refresh_data()
        if errors:
            QMessageBox.warning(self, "部分复制失败", "\n".join(errors[:10]))

    def _do_rename(self, rec, new_stem):
        """返回 (ok, err)。单文件重命名：改磁盘文件并更新索引"""
        new_stem = new_stem.strip().rstrip(".")
        if not new_stem:
            return False, "文件名不能为空"
        if any(c in new_stem for c in INVALID_CHARS):
            return False, "文件名不能包含字符 \\ / : * ? \" < > |"
        src = rec["path"]
        if not os.path.exists(src):
            return False, "文件不存在"
        ext = os.path.splitext(src)[1]
        dest = os.path.join(os.path.dirname(src), new_stem + ext)
        if os.path.normcase(src) == os.path.normcase(dest):
            return True, ""
        if os.path.exists(dest):
            return False, "目标文件已存在"
        try:
            os.rename(src, dest)
            if rec.get("id"):
                db.update_file_path(rec["id"], dest)
        except OSError as e:
            return False, str(e)
        return True, ""

    def _rename_one_dialog(self, rec):
        stem = os.path.splitext(os.path.basename(rec["path"]))[0]
        name, ok = QInputDialog.getText(
            self, "重命名", "新文件名（不含扩展名）：", text=stem)
        if not ok:
            return
        ok, err = self._do_rename(rec, name)
        if err:
            QMessageBox.warning(self, "重命名失败", err)
        self.refresh_data()

    def _on_file_created(self, path):
        try:
            st = os.stat(path)
            rec = scanner.process_file(path, os.path.splitext(path)[1].lower(), st)
            rec["id"] = db.upsert_file(rec)
        except Exception:
            pass
        self.refresh_data()

    def _delete_files(self, recs):
        if QMessageBox.question(
                self, "删除文件",
                f"将 {len(recs)} 个文件移入回收站（可恢复），确定吗？") != QMessageBox.Yes:
            return
        errors = []
        for rec in recs:
            try:
                send2trash(rec["path"])
                if rec.get("id"):
                    db.delete_file(rec["id"])
            except Exception as e:
                errors.append(f"{rec['path']}: {e}")
        self.refresh_data()
        if errors:
            QMessageBox.warning(self, "部分删除失败", "\n".join(errors[:10]))

    def _open_rename(self, recs):
        dlg = RenameDialog(recs, self)
        dlg.files_changed.connect(self.refresh_data)
        dlg.exec()

    def _rename_selected(self):
        recs = self._selected_recs(self.file_view)
        if not recs:
            QMessageBox.information(self, "提示", "请先在文件区选中要重命名的文件")
            return
        self._open_rename(recs)

    def _open_dedup(self):
        dlg = DedupDialog(self.all_files, self)
        dlg.files_changed.connect(self.refresh_data)
        dlg.exec()

    # ---------- 扫描 ----------

    def start_scan(self):
        if self._worker is not None:
            return
        self._worker = ScanWorker(self)
        self._worker.progress.connect(self._on_scan_progress)
        self._worker.file_added.connect(self._on_scan_file)
        self._worker.done.connect(self._on_scan_done)
        self.scan_label.setText("正在全盘扫描… 已处理 0 个文件")
        self.scan_label.show()
        self.scan_bar.show()
        self._worker.start()

    def _on_scan_progress(self, n):
        self.scan_label.setText(f"正在全盘扫描… 已处理 {n} 个文件")

    def _on_scan_file(self, rec):
        for i, r in enumerate(self.all_files):
            if r["id"] == rec["id"]:
                self.all_files[i] = rec
                break
        else:
            self.all_files.append(rec)
        if not self._refresh_timer.isActive():
            self._refresh_timer.start()

    def _on_scan_done(self, summary):
        self._worker = None
        self.scan_label.hide()
        self.scan_bar.hide()
        self.refresh_data()
        errs = summary["errors"]
        msg = (f"扫描完成：新增 {summary['added']}，更新 {summary['updated']}，"
               f"移除 {summary['removed']}，失败 {len(errs)}")
        if errs:
            log_path = db.DATA_DIR / "scan_errors.log"
            with open(log_path, "w", encoding="utf-8") as f:
                for p, e in errs:
                    f.write(f"{p} => {e}\n")
            msg += f"（失败详情见 data/scan_errors.log）"
        self.statusBar().showMessage(msg, 12000)

    def closeEvent(self, event):
        if self._worker is not None:
            self._worker.cancel()
            self._worker.wait(2000)
        super().closeEvent(event)
