try:
    import pymupdf as fitz
except ImportError:
    import fitz

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from . import models, theme


def _render_page(page, zoom):
    try:
        return page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    except AttributeError:
        return page.pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)


class PreviewPanel(QWidget):
    open_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("previewPanel")
        self._doc = None
        self._path = None
        self._page = 0
        self._zoom = 1.2

        self.page_label = QLabel("0 / 0")
        self.page_label.setObjectName("muted")
        self.page_label.setAlignment(Qt.AlignCenter)
        self.page_label.setMinimumWidth(70)

        self.prev_btn = QPushButton("◀")
        self.next_btn = QPushButton("▶")
        self.zoom_out_btn = QPushButton("－")
        self.zoom_in_btn = QPushButton("＋")
        self.fit_btn = QPushButton("适应宽度")
        self.open_btn = QPushButton("打开")
        self.open_btn.setObjectName("accentBtn")
        for b in (self.prev_btn, self.next_btn, self.zoom_out_btn, self.zoom_in_btn, self.fit_btn):
            b.setFixedWidth(40)
            b.setFocusPolicy(Qt.NoFocus)
        self.open_btn.setFocusPolicy(Qt.NoFocus)

        self.prev_btn.clicked.connect(self._prev)
        self.next_btn.clicked.connect(self._next)
        self.zoom_out_btn.clicked.connect(lambda: self._zoom_step(1 / 1.25))
        self.zoom_in_btn.clicked.connect(lambda: self._zoom_step(1.25))
        self.fit_btn.clicked.connect(self._fit_width)
        self.open_btn.clicked.connect(self._emit_open)

        tool = QHBoxLayout()
        tool.setSpacing(4)
        tool.addWidget(self.prev_btn)
        tool.addWidget(self.page_label)
        tool.addWidget(self.next_btn)
        tool.addStretch()
        tool.addWidget(self.zoom_out_btn)
        tool.addWidget(self.zoom_in_btn)
        tool.addWidget(self.fit_btn)
        tool.addWidget(self.open_btn)

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setWidget(self.image_label)
        self.scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)

        self.placeholder = QLabel()
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setWordWrap(True)
        self.placeholder.setObjectName("muted")
        self.placeholder.hide()

        self.info_label = QLabel()
        self.info_label.setObjectName("muted")
        self.info_label.setWordWrap(True)
        self.info_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addLayout(tool)
        lay.addWidget(self.scroll, 1)
        lay.addWidget(self.placeholder, 1)
        lay.addWidget(self.info_label)

    # ---------- 对外接口 ----------

    def show_file(self, rec):
        self.set_info(rec)
        self._close_doc()
        self._path = rec.get("path")
        self._page = 0
        if rec.get("ftype") != "pdf":
            self._show_placeholder("Word 文档不支持预览\n\n双击文件或点击「打开」\n用系统程序（Word/WPS）查看")
            self._update_nav(False)
            return
        try:
            self._doc = fitz.open(self._path)
        except Exception:
            self._doc = None
            self._show_placeholder("无法打开此 PDF\n\n文件可能已损坏或加密")
            self._update_nav(False)
            return
        if self._doc.needs_pass:
            self._close_doc()
            self._show_placeholder("此 PDF 已加密\n\n无法预览内容，可双击用系统阅读器打开")
            self._update_nav(False)
            return
        self.placeholder.hide()
        self.scroll.show()
        self._zoom = 1.2
        self._render()
        self._update_nav(True)

    def set_info(self, rec):
        if rec is None:
            self.info_label.setText("")
            return
        tags = rec.get("_tags") or []
        tag_text = "  ".join(f"● {t[1]}" for t in tags) or "无"
        lines = [
            f"<b style='color:{theme.INK}'>{rec.get('title') or rec.get('name')}</b>",
            f"类型：{'PDF' if rec.get('ftype') == 'pdf' else 'Word'}　·　大小：{models.fmt_size(rec.get('size'))}"
            + (f"　·　页数：{rec.get('pages')}" if rec.get("pages") else ""),
            f"修改时间：{models.fmt_time(rec.get('mtime'))}",
            f"标签：{tag_text}",
            f"<span style='color:{theme.MUTED}'>{rec.get('path')}</span>",
        ]
        self.info_label.setText("<br>".join(lines))

    # ---------- 内部 ----------

    def _close_doc(self):
        if self._doc is not None:
            try:
                self._doc.close()
            except Exception:
                pass
            self._doc = None
        self._path = None
        self.image_label.clear()

    def _show_placeholder(self, text):
        self.placeholder.setText(text)
        self.placeholder.show()
        self.scroll.hide()

    def _render(self):
        if self._doc is None:
            return
        try:
            page = self._doc.load_page(self._page)
            pix = _render_page(page, self._zoom)
            self.image_label.setPixmap(self._pixmap_from(pix))
        except Exception:
            self._show_placeholder("渲染页面失败")

    @staticmethod
    def _pixmap_from(pix):
        from PySide6.QtGui import QPixmap
        pm = QPixmap()
        pm.loadFromData(pix.tobytes("png"))
        return pm

    def _update_nav(self, enabled):
        self.prev_btn.setEnabled(enabled)
        self.next_btn.setEnabled(enabled)
        self.zoom_out_btn.setEnabled(enabled)
        self.zoom_in_btn.setEnabled(enabled)
        self.fit_btn.setEnabled(enabled)
        if enabled and self._doc is not None:
            self.page_label.setText(f"{self._page + 1} / {self._doc.page_count}")
        else:
            self.page_label.setText("0 / 0")

    def _prev(self):
        if self._doc and self._page > 0:
            self._page -= 1
            self._render()
            self._update_nav(True)

    def _next(self):
        if self._doc and self._page < self._doc.page_count - 1:
            self._page += 1
            self._render()
            self._update_nav(True)

    def _zoom_step(self, factor):
        self._zoom = max(0.4, min(3.0, self._zoom * factor))
        self._render()

    def _fit_width(self):
        if self._doc is None:
            return
        page = self._doc.load_page(self._page)
        w = self.scroll.viewport().width() - 20
        if page.rect.width and w > 0:
            self._zoom = max(0.2, w / page.rect.width)
            self._render()

    def _emit_open(self):
        if self._path:
            self.open_requested.emit(self._path)
