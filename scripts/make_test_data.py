"""生成测试数据：PDF（含元数据/无元数据/重复/损坏）+ Word 文件"""
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

try:
    import pymupdf as fitz
except ImportError:
    import fitz

ROOT = Path(__file__).resolve().parent.parent / "test_data"


def make_pdf(path, title, author, year, lines, thumb_text=None):
    doc = fitz.open()
    page = doc.new_page()
    text = "\n".join(lines)
    page.insert_text((72, 90), text, fontsize=13)
    if thumb_text:
        page.insert_text((72, 200), thumb_text, fontsize=30, color=(0, 0.6, 0.5))
    doc.set_metadata({"title": title, "author": author, "creationDate": f"D:{year}0101000000"})
    doc.save(str(path))
    doc.close()


def main():
    if ROOT.exists():
        shutil.rmtree(ROOT)
    (ROOT / "高等数学").mkdir(parents=True)
    (ROOT / "英语").mkdir(parents=True)
    (ROOT / "考研资料" / "政治").mkdir(parents=True)
    (ROOT / "论文").mkdir(parents=True)
    (ROOT / "word文档").mkdir(parents=True)

    make_pdf(ROOT / "高等数学" / "高数第一章-极限与连续.pdf", "高等数学 第一章 极限与连续",
             "同济大学", "2023", ["Chapter 1: Limits and Continuity", "Section 1.1 The Limit of a Function"],
             "LIMITS")
    make_pdf(ROOT / "高等数学" / "高数第二章-导数.pdf", "高等数学 第二章 导数与微分",
             "同济大学", "2023", ["Chapter 2: Derivatives", "Section 2.1 Definition of Derivative"],
             "DERIVATIVES")
    make_pdf(ROOT / "高等数学" / "习题集.pdf", "", "", "2022",
             ["Exercise Set for Calculus", "Problems 1-100"], "EXERCISES")
    make_pdf(ROOT / "英语" / "四级真题2020年6月.pdf", "CET-4 2020 June",
             "教育部考试中心", "2020", ["CET-4 Listening", "CET-4 Reading", "CET-4 Writing"], "CET-4")
    make_pdf(ROOT / "英语" / "四级真题2021年12月.pdf", "CET-4 2021 December",
             "教育部考试中心", "2021", ["CET-4 Listening", "CET-4 Reading"], "CET-4")
    make_pdf(ROOT / "英语" / "英语语法讲义.pdf", "English Grammar Notes",
             "王老师", "2019", ["Tense and Aspect", "Passive Voice"], "GRAMMAR")
    make_pdf(ROOT / "考研资料" / "政治" / "马原知识点汇总.pdf", "马克思主义基本原理 知识点汇总",
             "肖秀荣", "2023", ["Marxism Principles", "Dialectical Materialism"], "POLITICS")
    make_pdf(ROOT / "考研资料" / "政治" / "毛中特知识点汇总.pdf", "毛中特 知识点汇总",
             "肖秀荣", "2023", ["Mao Zedong Thought", "Socialism with Chinese Characteristics"], "POLITICS")
    make_pdf(ROOT / "考研资料" / "考研英语词汇.pdf", "考研英语词汇 5500",
             "朱伟", "2022", ["Vocabulary List", "Word 1 - Word 5500"], "VOCAB")
    make_pdf(ROOT / "论文" / "深度学习综述.pdf", "A Survey of Deep Learning",
             "LeCun et al.", "2015", ["Deep Learning Survey", "Neural Networks"], "DL")
    make_pdf(ROOT / "论文" / "Transformer论文.pdf", "Attention Is All You Need",
             "Vaswani et al.", "2017", ["Attention Mechanism", "Transformer Architecture"], "ATTN")
    make_pdf(ROOT / "论文" / "GPT论文.pdf", "Improving Language Understanding",
             "Radford et al.", "2018", ["Generative Pre-Training", "Language Models"], "GPT")

    # 重复文件（内容相同的副本，文件名不同）
    shutil.copy(ROOT / "英语" / "四级真题2020年6月.pdf", ROOT / "考研资料" / "四级真题副本.pdf")
    shutil.copy(ROOT / "高等数学" / "高数第一章-极限与连续.pdf", ROOT / "高等数学" / "高数第一章-副本.pdf")

    # Word 文件（扫描器只记录文件名，内容无所谓）
    for name in ["开题报告.docx", "文献综述.doc", "读书笔记.docx", "学习计划.docx"]:
        (ROOT / "word文档" / name).write_bytes(b"fake word content: " + name.encode("utf-8") * 10)

    # 损坏的 PDF（无法解析）
    (ROOT / "论文" / "损坏的文件.pdf").write_bytes(b"\x00\x01\x02\x03garbage not a pdf\xff\xfe" * 50)

    # 无扩展名/其他格式（应被忽略）
    (ROOT / "英语" / "笔记.txt").write_text("should be ignored", encoding="utf-8")

    pdf_n = sum(1 for p in ROOT.rglob("*.pdf") if p.is_file())
    print(f"测试数据已生成：{ROOT}")
    print(f"PDF 文件：{pdf_n} 个（含 2 对重复、1 个损坏），Word：4 个，其他：1 个")


if __name__ == "__main__":
    main()
