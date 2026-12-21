"""Read the supplied ordinary-program matrix by its ruled cells, not flattened text."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

OUTCOMES = ["工程知识", "问题分析", "设计/开发解决方案", "研究", "使用现代工具", "工程与可持续发展", "工程伦理和职业规范", "个人与团队", "沟通", "项目管理", "终身学习"]


def normalized(value):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", value))


def read_associations(path: Path, source: dict, courses: list[dict]) -> dict:
    import fitz

    rows = []
    with fitz.open(path) as doc:
        for number in (6, 7):
            page = doc[number - 1]
            horizontal, vertical = set(), set()
            for drawing in page.get_drawings():
                for item in drawing["items"]:
                    if item[0] != "l":
                        continue
                    a, b = item[1:3]
                    if abs(a.y - b.y) < .1 and abs(a.x - b.x) > 100:
                        horizontal.add(round(a.y, 2))
                    if abs(a.x - b.x) < .1 and abs(a.y - b.y) > 100:
                        vertical.add(round(a.x, 2))
            xs, ys = sorted(vertical), sorted(horizontal)
            if len(xs) != 14 or len(ys) < 10:
                raise ValueError("毕业要求关联表的网格改变，需要复核，不能猜测勾选列")
            words = page.get_text("words")
            headings = [w for w in words if re.fullmatch(r"\d{1,2}\.", w[4]) and ys[0] < w[1] < ys[1]]
            if sorted(int(w[4][:-1]) for w in headings) != list(range(1, 12)):
                raise ValueError("关联表没有完整十一列标题")
            for w in headings:
                i = int(w[4][:-1])
                if not xs[i + 1] < (w[0] + w[2]) / 2 < xs[i + 2]:
                    raise ValueError("关联表标题与列坐标不一致")
            for top, bottom in zip(ys[1:-1], ys[2:]):
                name = normalized(page.get_textbox(fitz.Rect(xs[1] + .5, top + .5, xs[2] - .5, bottom - .5)))
                if not name:
                    raise ValueError("关联表课程名称单元格为空")
                mapped = []
                for i in range(11):
                    marks = [w for w in words if xs[i + 2] < (w[0] + w[2]) / 2 < xs[i + 3] and top < (w[1] + w[3]) / 2 < bottom]
                    if any(w[4] not in ("\uf050", "✓", "√") for w in marks) or len(marks) > 1:
                        raise ValueError("关联单元格不是单个勾选标记")
                    if marks:
                        mapped.append(i + 1)
                if not mapped:
                    raise ValueError("课程行没有毕业要求勾选，需检查网格")
                rows.append({"name": name, "outcome_ids": mapped, "source_id": source["id"], "sha256": source["sha256"],
                             "filename": source["filename"], "page": number, "bbox": [xs[1], top, xs[-1], bottom],
                             "course_ids_exact_name": [c["course_id"] for c in courses if normalized(c["name"]) == name]})
    if len({r["name"] for r in rows}) != len(rows):
        raise ValueError("关联表出现重复行，不自动累加")
    return {"version": 2024, "program_type": "普通本科", "rows": rows,
            "outcomes": [{"id": i + 1, "label": label, "mapped_rows": sum(i + 1 in r["outcome_ids"] for r in rows)} for i, label in enumerate(OUTCOMES)],
            "interpretation": "学校正式方案声明的课程—毕业要求关联；不是考核达成率、学生能力测量或岗位技能语义匹配分。合并课程/类别行不强配单门课程代码。",
            "review": "两页原表渲染已检查；网格、列号、单元格勾选与引用坐标程序校验。"}
