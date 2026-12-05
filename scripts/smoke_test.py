"""冒烟测试：无界面验证扫描/索引/重复检测/重命名逻辑，再离屏渲染 UI 截图"""
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ROOT = Path(__file__).resolve().parent.parent
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from app import database as db  # noqa: E402
from app import models  # noqa: E402
from app import scanner  # noqa: E402

FAILED = []


def check(name, cond, extra=""):
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name} {extra}")
    if not cond:
        FAILED.append(name)


def run_scan_sync(root_dir):
    """同步执行一次扫描（复用 ScanWorker 的核心逻辑）"""
    index = db.get_index_map()
    seen = set()
    added = 0
    errors = []
    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [d for d in dirnames if d.lower() not in scanner.SKIP_DIRS]
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in scanner.SUPPORTED_EXT:
                continue
            path = os.path.join(dirpath, fn)
            st = os.stat(path)
            seen.add(path)
            if index.get(path) == (st.st_size, st.st_mtime):
                continue
            try:
                rec = scanner.process_file(path, ext, st)
            except Exception as e:
                errors.append((path, str(e)))
                continue
            rec["id"] = db.upsert_file(rec)
            added += 1
    removed = db.remove_missing_paths(seen, [str(root_dir)[:3].lower()])
    return added, removed, errors


def main():
    # 干净环境
    if db.DATA_DIR.exists():
        shutil.rmtree(db.DATA_DIR)

    test_root = ROOT / "test_data"
    if not test_root.exists():
        print("测试数据不存在，请先运行 scripts/make_test_data.py")
        sys.exit(1)

    print("== 1. 扫描索引 ==")
    added, removed, errors = run_scan_sync(test_root)
    files = db.get_all_files()
    pdfs = [f for f in files if f["ftype"] == "pdf"]
    words = [f for f in files if f["ftype"] == "word"]
    check("扫描入库文件数", len(files) == 18, f"(实际 {len(files)}，PDF {len(pdfs)}，Word {len(words)})")
    check("损坏 PDF 计入错误", len(errors) == 1, f"(错误 {len(errors)} 个)")
    check("非目标扩展名被忽略", all(".txt" not in f["path"] for f in files))
    check("PDF 提取元数据", any(f["title"] == "高等数学 第一章 极限与连续" for f in pdfs))
    check("PDF 页数", all(f["pages"] and f["pages"] > 0 for f in pdfs if "损坏" not in f["path"]))
    check("纯名字视图（无缩略图）", all(not f["thumb"] for f in files))
    check("Word 有 MD5", all(w["md5"] for w in words))

    print("== 2. 增量扫描 ==")
    added2, removed2, _ = run_scan_sync(test_root)
    check("增量扫描无重复入库", added2 == 0, f"(新增 {added2})")

    print("== 3. 重复检测 ==")
    from collections import defaultdict
    groups = defaultdict(list)
    for f in files:
        if f["md5"]:
            groups[f["md5"]].append(f)
    dup_groups = [g for g in groups.values() if len(g) > 1]
    check("重复分组", len(dup_groups) == 2, f"(共 {len(dup_groups)} 组)")

    print("== 4. 标签 ==")
    tid = db.add_tag("考研", "#00F5D4")
    check("添加标签", tid is not None)
    check("重复标签拒绝", db.add_tag("考研", "#00F5D4") is None)
    db.set_file_tags(pdfs[0]["id"], [tid])
    tags_map = db.get_file_tags_map()
    check("文件-标签关联", tags_map.get(pdfs[0]["id"]) == [(tid, "考研", "#00F5D4")])
    db.delete_tag(tid)
    check("删除标签后关联清除", db.get_file_tags_map().get(pdfs[0]["id"]) is None)

    print("== 5. 重命名模板 ==")
    from app.ui.rename_dialog import _resolve
    rec = {"path": r"D:\x\高数.pdf", "name": "高数", "title": "高数讲义", "author": "张三",
           "year": "2023", "pages": 100}
    new = _resolve("{title}-{author}-{year}-{pages}页", rec, 0)
    check("模板解析", new == "高数讲义-张三-2023-100页.pdf", f"({new})")

    print("== 6. 增量移除 ==")
    stray = test_root / "临时文件.pdf"
    shutil.copy(test_root / "论文" / "GPT论文.pdf", stray)
    run_scan_sync(test_root)
    os.remove(stray)
    _, removed3, _ = run_scan_sync(test_root)
    check("磁盘消失的文件从索引移除", removed3 == 1, f"(移除 {removed3})")

    print("== 7. UI 离屏渲染 ==")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from app import theme
    from app.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(theme.QSS)
    from app.ui.folder_tree import drive_display_name
    check("盘符显示名", drive_display_name("C:/") == "C盘"
          and drive_display_name("d:/") == "D盘"
          and drive_display_name("C:/Users") is None)
    from app.models import HEADER_ROLE, fmt_location, sort_files
    check("简要位置显示", fmt_location(r"D:\文档\高等数学") == "D盘 · 高等数学"
          and fmt_location("D:/") == "D盘")

    win = MainWindow()
    win.show()
    for _ in range(20):
        app.processEvents()
    tree = win.folder_tree
    top = [tree.model().index(i, 0).data() for i in range(tree.model().rowCount())]
    check("文件夹树顶层为盘符", bool(top) and all(str(t).endswith("盘") for t in top),
          f"(顶层: {top})")
    check("中间文件列表（分组后文件数不变）", len(win.file_model.files) == 18,
          f"(文件 {len(win.file_model.files)} 个，共 {win.file_model.rowCount()} 行)")
    # 点击文件夹树过滤
    if tree.model().rowCount():
        idx = tree.model().index(0, 0)
        win._on_folder_selected(tree.model().filePath(idx))
        app.processEvents()
        check("点击盘过滤生效", win.folder_filter is not None)
    win._show_all()
    app.processEvents()
    check("全部文件清除筛选", win.folder_filter is None and len(win.file_model.files) == 18)
    # 收藏：入库、筛选、清除
    rec_a, rec_b = win.file_model.files[0], win.file_model.files[1]
    db.add_favorite(rec_a["id"])
    db.add_favorite(rec_b["id"])
    db.add_favorite(rec_a["id"])  # 重复收藏幂等
    win.refresh_data()
    app.processEvents()
    check("收藏入库并加载", win.favorite_ids == {rec_a["id"], rec_b["id"]},
          f"(收藏 {len(win.favorite_ids)} 个)")
    win.fav_btn.click()
    app.processEvents()
    check("收藏筛选只显示收藏文件",
          win.favorite_filter and len(win.file_model.files) == 2,
          f"(显示 {len(win.file_model.files)} 个)")
    win._show_all()
    app.processEvents()
    check("全部文件清除收藏筛选",
          not win.favorite_filter and len(win.file_model.files) == 18)
    db.remove_favorite(rec_a["id"])
    db.remove_favorite(rec_b["id"])
    win.refresh_data()
    app.processEvents()
    check("取消收藏清空", not win.favorite_ids)
    # 分组标题行与文件夹一一对应
    headers = [win.file_model.index(i, 0) for i in range(win.file_model.rowCount())
               if win.file_model.index(i, 0).data(HEADER_ROLE)]
    folders = {os.path.dirname(f["path"]) for f in win.file_model.files}
    check("分组标题行数量与文件夹数一致", len(headers) == len(folders),
          f"(标题 {len(headers)}，文件夹 {len(folders)})")

    # 点击分组标题 → 只看该文件夹
    hdr = headers[0]
    folder0 = hdr.data(HEADER_ROLE)
    win.file_view.clicked.emit(hdr)
    app.processEvents()
    check("点击分组标题过滤该文件夹",
          win.folder_filter == folder0
          and all(os.path.normcase(os.path.dirname(f["path"])) == os.path.normcase(folder0)
                  for f in win.file_model.files),
          f"({folder0})")
    win._show_all()
    app.processEvents()

    # 点击文件 → 左侧文件夹树定位到所在目录（跳过标题行）
    first_file = next(i for i in range(win.file_model.rowCount())
                      if win.file_model.index(i, 0).data(Qt.UserRole) is not None)
    win.file_view.setCurrentIndex(win.file_model.index(first_file, 0))
    for _ in range(10):
        app.processEvents()
    rec0 = win.file_model.files[0]
    cur = win.folder_tree.currentIndex()
    check("点击文件定位到所在文件夹",
          cur.isValid() and os.path.normcase(os.path.normpath(
              win.folder_tree.model().filePath(cur))) ==
          os.path.normcase(os.path.normpath(rec0["folder"])),
          f"({rec0['folder']})")

    # 排序
    sample = [
        {"path": r"D:\a\张.pdf", "size": 300, "mtime": 3},
        {"path": r"D:\b\李.pdf", "size": 100, "mtime": 1},
        {"path": r"D:\c\王.pdf", "size": 200, "mtime": 2},
    ]
    names = [os.path.basename(r["path"]) for r in sort_files(sample, "name", False)]
    if models._HAS_PINYIN:
        check("名称拼音排序", names == ["李.pdf", "王.pdf", "张.pdf"], f"({names})")
    else:
        check("名称排序（无 pypinyin，按码点）", names == ["张.pdf", "李.pdf", "王.pdf"], f"({names})")
    sizes = [r["size"] for r in sort_files(sample, "size", True)]
    check("大小降序", sizes == [300, 200, 100], f"({sizes})")
    times = [r["mtime"] for r in sort_files(sample, "mtime", False)]
    check("时间升序（方向切换后）", times == [1, 2, 3], f"({times})")

    win.sort_combo.setCurrentIndex(2)  # 大小
    app.processEvents()
    check("切换大小排序默认降序", win.sort_desc and win.sort_dir_btn.text() == "↓")
    win.sort_dir_btn.click()
    app.processEvents()
    check("方向按钮切换为升序", not win.sort_desc and win.sort_dir_btn.text() == "↑")
    win.sort_combo.setCurrentIndex(0)  # 名称
    app.processEvents()
    check("切回名称排序恢复升序", not win.sort_desc and win.sort_dir_btn.text() == "↑")
    for name, widget in [("main", win), ("list", win.file_view)]:
        shot_dir = ROOT / "scripts" / "shots"
        shot_dir.mkdir(exist_ok=True)
        widget.grab().save(str(shot_dir / f"{name}.png"))
    check("UI 构建与渲染", True, "(截图保存到 scripts/shots/)")
    win.close()

    print("== 8. 文件管理操作 ==")
    from app.ui.folder_tree import create_blank_pdf

    blank_dir = test_root / "新建测试"
    blank_dir.mkdir(exist_ok=True)
    blank = blank_dir / "空白.pdf"
    create_blank_pdf(blank)
    doc = scanner.fitz.open(str(blank))
    blank_pages = doc.page_count
    doc.close()
    check("新建空白 PDF（1 页有效文件）", blank.exists() and blank_pages == 1,
          f"({blank_pages} 页)")

    run_scan_sync(test_root)
    ids = db.get_file_ids_map()
    blank_id = ids.get(str(blank))
    check("新建 PDF 入库", blank_id is not None)

    ok, err = win._do_rename({"id": blank_id, "path": str(blank)}, "空白2")
    renamed = blank_dir / "空白2.pdf"
    check("单文件重命名", ok and os.path.exists(str(renamed)), f"({err})")
    ok, err = win._do_rename({"id": blank_id, "path": str(renamed)}, "空白")
    check("重命名回原名", ok and blank.exists())
    ok, err = win._do_rename({"id": blank_id, "path": str(blank)}, "a*b")
    check("非法字符拒绝", not ok, f"({err})")

    copy_dir = test_root / "复制测试"
    copy_dir.mkdir(exist_ok=True)
    src_pdf = test_root / "论文" / "GPT论文.pdf"
    win._copy_files([{"id": None, "path": str(src_pdf)}], str(copy_dir))
    copied = copy_dir / "GPT论文.pdf"
    check("复制到文件夹", copied.exists())
    check("副本入库", db.get_file_ids_map().get(str(copied)) is not None)

    shutil.rmtree(copy_dir)
    _, removed4, _ = run_scan_sync(test_root)
    check("删除副本后索引移除", removed4 == 1, f"(移除 {removed4})")
    db.add_favorite(blank_id)
    check("收藏新建文件", blank_id in db.get_favorite_ids())
    shutil.rmtree(blank_dir)
    _, removed5, _ = run_scan_sync(test_root)
    check("清理新建文件后索引移除", removed5 == 1, f"(移除 {removed5})")
    check("删除文件级联清理收藏", not db.get_favorite_ids())

    print()
    if FAILED:
        print(f"共 {len(FAILED)} 项失败：{FAILED}")
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
