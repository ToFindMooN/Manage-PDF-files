import os
import hashlib
from datetime import datetime

try:
    import pymupdf as fitz
except ImportError:
    import fitz

from PySide6.QtCore import QThread, Signal

from . import database as db

SUPPORTED_EXT = {".pdf", ".doc", ".docx"}
PDF_EXT = {".pdf"}
WORD_EXT = {".doc", ".docx"}

# 跳过的目录（按目录名匹配，全盘扫描时排除系统/缓存目录）
SKIP_DIRS = {
    "$recycle.bin", "system volume information", "windows", "program files",
    "program files (x86)", "programdata", "appdata", "node_modules",
    "python312", "python311", "python310", "python39", "miniconda3",
    "anaconda3", ".git", ".svn", ".idea", ".vscode", "__pycache__",
    "site-packages", "packages", "msys64", "perflogs",
}

def list_drives():
    drives = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        p = f"{letter}:\\"
        try:
            if os.path.exists(p):
                drives.append(p)
        except OSError:
            pass
    return drives


def _md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _extract_year(creation_date):
    if creation_date and creation_date.startswith("D:") and len(creation_date) >= 6:
        y = creation_date[2:6]
        if y.isdigit():
            return y
    return None


def process_file(path, ext, st):
    folder, filename = os.path.split(path)
    name, _ = os.path.splitext(filename)
    rec = {
        "path": path,
        "folder": folder,
        "name": name,
        "ftype": "pdf" if ext in PDF_EXT else "word",
        "title": name,
        "author": "",
        "year": str(datetime.fromtimestamp(st.st_mtime).year),
        "pages": None,
        "size": st.st_size,
        "mtime": st.st_mtime,
        "thumb": None,
        "md5": _md5(path),
    }
    if rec["ftype"] == "pdf":
        doc = fitz.open(path)
        try:
            try:
                meta = doc.metadata or {}
                title = (meta.get("title") or "").strip()
                author = (meta.get("author") or "").strip()
                rec["title"] = title or name
                rec["author"] = author
                rec["pages"] = doc.page_count
                year = _extract_year(meta.get("creationDate"))
                if year:
                    rec["year"] = year
            except Exception:
                pass  # 加密或结构异常的 PDF：只按文件名索引
        finally:
            doc.close()
    return rec


class ScanWorker(QThread):
    progress = Signal(int)          # 已处理文件数
    file_added = Signal(dict)       # 单个文件入库
    done = Signal(dict)             # 汇总：added/updated/removed/errors

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop = False

    def cancel(self):
        self._stop = True

    def run(self):
        self._stop = False
        index = db.get_index_map()
        seen = set()
        added = updated = 0
        errors = []
        drives = [d.lower() for d in list_drives()]

        for drive in list_drives():
            if self._stop:
                break
            for dirpath, dirnames, filenames in os.walk(drive, onerror=lambda e: None):
                if self._stop:
                    break
                dirnames[:] = [
                    d for d in dirnames
                    if d.lower() not in SKIP_DIRS and not d.startswith(".")
                ]
                for fn in filenames:
                    ext = os.path.splitext(fn)[1].lower()
                    if ext not in SUPPORTED_EXT:
                        continue
                    path = os.path.join(dirpath, fn)
                    try:
                        st = os.stat(path)
                    except OSError:
                        continue
                    seen.add(path)
                    if index.get(path) == (st.st_size, st.st_mtime):
                        continue
                    try:
                        rec = process_file(path, ext, st)
                    except Exception as e:
                        errors.append((path, str(e)))
                        continue
                    rec["id"] = db.upsert_file(rec)
                    if path in index:
                        updated += 1
                    else:
                        added += 1
                    self.file_added.emit(rec)
                    self.progress.emit(len(seen))

        removed = 0
        if not self._stop:
            removed = db.remove_missing_paths(seen, drives)

        self.done.emit({
            "added": added,
            "updated": updated,
            "removed": removed,
            "errors": errors,
            "cancelled": self._stop,
        })
