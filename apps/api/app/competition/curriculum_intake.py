"""Versioned native-text curriculum intake with explicit unresolved-row auditing.

This parser never converts weeks to hours, infers student mastery, or silently
chooses between ordinary and special-track programs with the same major/year.
"""
from __future__ import annotations

import re

CODE = re.compile(r"\b[BT][A-Z0-9]{8,9}\b")
NUMBERS = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)(?![\d.])")


def parse_native_plan(pages: list[dict], *, source_id: str, major: str, version: int,
                      program_type: str, major_code: str, market_profile_ids: list[str]) -> dict:
    courses = {}
    minimum = None
    unresolved = []
    duplicates = []
    conflicts = []
    table_started = False
    coded_occurrences = 0
    for page in pages:
        text = page["text"]
        found = re.search(r"毕业总学分\s*[:：]\s*(\d+(?:\.\d+)?)", text)
        if found:
            observed = float(found[1])
            if minimum is not None and minimum != observed:
                raise ValueError("原件毕业学分出现冲突，需明确选用范围")
            minimum = observed
        if re.search(r"四[、．.]\s*课程设置与学分分布", text):
            table_started = True
        if not table_started:
            continue
        chapter_end = re.search(r"(?m)^\s*五[、．.]", text)
        if chapter_end:
            text = text[:chapter_end.start()]
            table_started = False
        matches = list(CODE.finditer(text))
        for i, match in enumerate(matches):
            coded_occurrences += 1
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            span = text[match.end():end]
            candidates=[m for position in re.finditer(r"(?<![\w.])\d",span)
                        if (m:=NUMBERS.match(span,position.start())) and 0<=float(m[1])<=30
                        and 0<int(m[2])<=800 and int(m[2])==sum(int(m[k]) for k in (3,4,5))]
            numbers = candidates[0] if candidates else None
            quote = text[match.start():min(end, match.end() + 750)]
            if numbers is None:
                unresolved.append({"course_id": match[0], "page": page["page"], "quote": quote,
                                   "reason": "未找到完整五列学分/学时；周数或跨页行不自动换算"})
                continue
            raw_name = span[:numbers.start()].strip()
            # Bilingual tables place the English name on separate lines. Keep
            # the Chinese name for display and preserve the full source quote.
            lines = [line.strip() for line in raw_name.splitlines() if line.strip()]
            chinese = []
            for line in lines:
                if re.search(r"[\u4e00-\u9fff]", line):
                    chinese.append(line)
                elif chinese:
                    break
            name = re.sub(r"\s+", "", "".join(chinese) if chinese else raw_name)
            credits, hours, theory, experiment, practice = [float(numbers[1]), *map(int, numbers.groups()[1:])]
            if not name or len(name) > 100 or hours != theory + experiment + practice:
                unresolved.append({"course_id": match[0], "page": page["page"], "quote": quote,
                                   "reason": "名称或分项学时未通过确定性检查"})
                continue
            tail = span[numbers.end():]
            item = {"course_id": match[0], "name": name, "credits": credits, "hours": hours,
                    "theory_hours": theory, "experiment_hours": experiment, "practice_hours": practice,
                    "source_id": source_id, "page": page["page"], "version": version, "quote": quote,
                    "requirement": "必修" if re.search(r"^\s*[一二三四五六七八\s秋春夏/、]*必修", tail) else "见原表（含合并单元格）",
                    "credit_scope": "列示课程含备选项，不能求和替代毕业学分或每名学生实际修读量"}
            previous = courses.get(item["course_id"])
            if previous:
                same = all(previous[k] == item[k] for k in ("name", "credits", "hours", "theory_hours", "experiment_hours", "practice_hours"))
                record = {"course_id": item["course_id"], "page": page["page"], "first_page": previous["page"], "quote": quote}
                if same:
                    duplicates.append({**record, "resolution": "同代码同数值重复列示，保留首次课程和本次原件位置，不累计两次"})
                else:
                    conflicts.append({**record, "field": "同一方案课程代码冲突", "observation": "同代码课程名称或学时不同；该代码从可调整课程中排除"})
                continue
            courses[item["course_id"]] = item
        if chapter_end:
            break
    for conflict in conflicts:
        courses.pop(conflict["course_id"], None)
    if minimum is None or len(courses) < 40:
        raise ValueError("未识别完整的当年方案表及毕业学分，不能作为可执行课程调整输入")
    return {"source_id": source_id, "major": major, "major_code": major_code, "version": version,
            "program_type": program_type, "minimum_credits": minimum, "courses": list(courses.values()),
            "market_profile_ids": market_profile_ids, "source_conflicts": conflicts,
            "uncoded_requirements": "无代码、按周、跨页或未守恒课程保留在解析审计与原件中，未编造学时；所有选修规则以原方案为准。",
            "intake_audit": {"method": "native-text-course-table-1", "coded_occurrences": coded_occurrences,
                             "accepted_unique_courses": len(courses), "duplicate_occurrences": duplicates,
                             "unresolved_rows": unresolved, "content_review": "需结合原页复核；通过行结构与学时校验不等于教学内容准确率"}}
