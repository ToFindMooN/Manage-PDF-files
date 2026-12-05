import sqlite3
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
THUMBS_DIR = DATA_DIR / "thumbs"
DB_PATH = DATA_DIR / "library.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    path   TEXT UNIQUE NOT NULL,
    folder TEXT NOT NULL,
    name   TEXT NOT NULL,
    ftype  TEXT NOT NULL,
    title  TEXT,
    author TEXT,
    year   TEXT,
    pages  INTEGER,
    size   INTEGER,
    mtime  REAL,
    thumb  TEXT,
    md5    TEXT
);
CREATE TABLE IF NOT EXISTS tags (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name  TEXT UNIQUE NOT NULL,
    color TEXT
);
CREATE TABLE IF NOT EXISTS file_tags (
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    tag_id  INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (file_id, tag_id)
);
CREATE TABLE IF NOT EXISTS favorites (
    file_id INTEGER PRIMARY KEY
        REFERENCES files(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_files_folder ON files(folder);
CREATE INDEX IF NOT EXISTS idx_files_md5 ON files(md5);
"""


def _connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(_SCHEMA)
    return con


def _row_to_dict(row):
    return dict(row) if row is not None else None


# ---------- 文件 ----------

def upsert_file(rec):
    with _connect() as con:
        con.execute(
            """INSERT INTO files (path, folder, name, ftype, title, author, year,
                                  pages, size, mtime, thumb, md5)
               VALUES (:path, :folder, :name, :ftype, :title, :author, :year,
                       :pages, :size, :mtime, :thumb, :md5)
               ON CONFLICT(path) DO UPDATE SET
                   folder=:folder, name=:name, ftype=:ftype, title=:title,
                   author=:author, year=:year, pages=:pages, size=:size,
                   mtime=:mtime, thumb=:thumb, md5=:md5""",
            rec,
        )
        row = con.execute("SELECT id FROM files WHERE path = ?", (rec["path"],)).fetchone()
        return row["id"]


def get_index_map():
    """path -> (size, mtime)，用于增量扫描比对"""
    with _connect() as con:
        rows = con.execute("SELECT path, size, mtime FROM files").fetchall()
    return {r["path"]: (r["size"], r["mtime"]) for r in rows}


def get_all_files():
    with _connect() as con:
        rows = con.execute("SELECT * FROM files").fetchall()
    return [_row_to_dict(r) for r in rows]


def get_file_ids_map():
    with _connect() as con:
        rows = con.execute("SELECT id, path FROM files").fetchall()
    return {r["path"]: r["id"] for r in rows}


def remove_missing_paths(seen_paths, drives):
    """删除索引中（属于已扫描盘符且磁盘上已不存在）的文件记录。返回删除数。"""
    with _connect() as con:
        rows = con.execute("SELECT id, path FROM files").fetchall()
    doomed = []
    for r in rows:
        p = r["path"]
        if p in seen_paths:
            continue
        drive = p[:3] if len(p) >= 3 else ""
        if drive.lower() not in drives:
            continue
        doomed.append(r["id"])
    if not doomed:
        return 0
    with _connect() as con:
        for i in range(0, len(doomed), 900):
            chunk = doomed[i:i + 900]
            con.execute(
                "DELETE FROM files WHERE id IN (%s)" % ",".join("?" * len(chunk)),
                chunk,
            )
    return len(doomed)


def update_file_path(file_id, new_path):
    folder, filename = os.path.split(new_path)
    name, _ = os.path.splitext(filename)
    with _connect() as con:
        con.execute(
            "UPDATE files SET path=?, folder=?, name=? WHERE id=?",
            (new_path, folder, name, file_id),
        )


def delete_file(file_id):
    with _connect() as con:
        con.execute("DELETE FROM files WHERE id=?", (file_id,))

def add_favorite(file_id):
    """添加收藏"""
    with _connect() as con:
        con.execute(
            "INSERT OR IGNORE INTO favorites (file_id) VALUES (?)",
            (file_id,),
        )

def remove_favorite(file_id):
    """取消收藏"""
    with _connect() as con:
        con.execute(
            "DELETE FROM favorites WHERE file_id=?",
            (file_id,),
        )


def get_favorite_ids():
    """获取所有收藏文件 ID"""
    with _connect() as con:
        rows = con.execute(
            "SELECT file_id FROM favorites"
        ).fetchall()

    return {r["file_id"] for r in rows}

# ---------- 标签 ----------

def get_tags():
    with _connect() as con:
        rows = con.execute("SELECT * FROM tags ORDER BY id").fetchall()
    return [_row_to_dict(r) for r in rows]


def add_tag(name, color):
    with _connect() as con:
        try:
            cur = con.execute("INSERT INTO tags (name, color) VALUES (?, ?)", (name, color))
            return cur.lastrowid
        except sqlite3.IntegrityError:
            return None


def delete_tag(tag_id):
    with _connect() as con:
        con.execute("DELETE FROM tags WHERE id=?", (tag_id,))


def get_file_tags_map():
    """file_id -> [(tag_id, name, color)]"""
    with _connect() as con:
        rows = con.execute(
            """SELECT ft.file_id, t.id, t.name, t.color
               FROM file_tags ft JOIN tags t ON t.id = ft.tag_id"""
        ).fetchall()
    result = {}
    for r in rows:
        result.setdefault(r["file_id"], []).append((r["id"], r["name"], r["color"]))
    return result


def set_file_tags(file_id, tag_ids):
    with _connect() as con:
        con.execute("DELETE FROM file_tags WHERE file_id=?", (file_id,))
        con.executemany(
            "INSERT OR IGNORE INTO file_tags (file_id, tag_id) VALUES (?, ?)",
            [(file_id, t) for t in tag_ids],
        )


def add_tag_to_files(file_ids, tag_id):
    with _connect() as con:
        con.executemany(
            "INSERT OR IGNORE INTO file_tags (file_id, tag_id) VALUES (?, ?)",
            [(f, tag_id) for f in file_ids],
        )


def remove_tag_from_files(file_ids, tag_id):
    with _connect() as con:
        con.executemany(
            "DELETE FROM file_tags WHERE file_id=? AND tag_id=?",
            [(f, tag_id) for f in file_ids],
        )
