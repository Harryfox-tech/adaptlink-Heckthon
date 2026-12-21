"""Keep curriculum versions, population levels and cited pages separate."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

from .prepare import sha256, write_json
from .associations import read_associations

COURSE_ROW = re.compile(r"(?P<code>[BT][A-Z0-9]{9})\s+(?P<name>.+?)\s+(?P<credits>\d+(?:\.\d+)?)\s+(?P<hours>\d+)\s+(?P<theory>\d+)\s+(?P<experiment>\d+)\s+(?P<practice>\d+)",re.S)


class PlainHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden=0;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in {"script","style"}:self.hidden+=1
        if tag in {"p","div","br","tr","h1","h2","h3","li"} and not self.hidden:self.parts.append("\n")
    def handle_endtag(self,tag):
        if tag in {"script","style"} and self.hidden:self.hidden-=1
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)
    def value(self):return re.sub(r"\n[ \t]*\n+","\n\n","".join(self.parts)).strip()


def courses_from_pages(pages: list[dict], source_id: str, version: int) -> tuple[list[dict],float|None]:
    courses=[];minimum=None
    for page in pages:
        text=page["text"]
        match=re.search(r"毕业总学分\s*[:：]\s*(\d+(?:\.\d+)?)",text)
        if match:minimum=float(match.group(1))
        if not 9<=page["page"]<=15:continue
        matches=list(COURSE_ROW.finditer(text))
        for i,m in enumerate(matches):
            end=matches[i+1].start() if i+1<len(matches) else len(text)
            tail=text[m.end():end]
            quote=text[m.start():min(end,m.end()+180)]
            name=re.sub(r"\s+","",m["name"])
            if len(name)>90:raise ValueError("课程行跨越表头，需复核表格解析")
            item={"course_id":m["code"],"name":name,"credits":float(m["credits"]),"hours":int(m["hours"]),
                  "theory_hours":int(m["theory"]),"experiment_hours":int(m["experiment"]),"practice_hours":int(m["practice"]),
                  "version":version,"source_id":source_id,"page":page["page"],"quote":quote,
                  "requirement":"必修" if "必修" in tail else "限修" if "限修" in tail else "任修" if "任修" in tail else "合并单元格，见原表",
                  "credit_scope":"列示课程可选项；不将全部选修课相加为毕业学分"}
            if item["hours"] != item["theory_hours"]+item["experiment_hours"]+item["practice_hours"]:
                raise ValueError(f"{version} {item['course_id']} 的分项学时与总学时不一致")
            courses.append(item)
    if len({c["course_id"] for c in courses})!=len(courses):raise ValueError("同版本课程代码重复，不能直接合并")
    return courses,minimum


def compare_plans(before: list[dict], after: list[dict]) -> list[dict]:
    """A code migration is not evidence that a course was introduced or deleted."""
    left={c["course_id"]:c for c in before};right={c["course_id"]:c for c in after}
    fields=["name","credits","hours","theory_hours","experiment_hours","practice_hours"]
    changes=[]
    for code in sorted(left.keys() & right.keys()):
        a,b=left.pop(code),right.pop(code)
        changed=[f for f in fields if a[f]!=b[f]]
        if changed:changes.append({"type":"changed","fields":changed,"before":a,"after":b})
    def name(c):return re.sub(r"\s+","",unicodedata.normalize("NFKC",c["name"]))
    for code,a in list(left.items()):
        candidates=[(key,b) for key,b in right.items() if name(a)==name(b)]
        if len(candidates)!=1 or sum(name(c)==name(a) for c in left.values())!=1:continue
        key,b=candidates[0];left.pop(code);right.pop(key)
        changes.append({"type":"recoded_candidate","fields":[f for f in fields if a[f]!=b[f]],"before":a,"after":b})
    for typ,items in (("removed_candidate",left),("added_candidate",right)):
        changes.extend({"type":typ,"fields":[],"before":c if typ=="removed_candidate" else None,"after":c if typ=="added_candidate" else None} for c in items.values())
    return changes


def build_campus(root: Path, output: Path, progress=print) -> dict:
    from pypdf import PdfReader
    from docx import Document
    import openpyxl

    sources=[];passages=[];plans=[];comparison_plans=[];syllabi=[];source_urls={}
    index=root/"来源与缺项清单.xlsx"
    if index.exists():
        book=openpyxl.load_workbook(index,read_only=True,data_only=True)
        for row in book[book.sheetnames[0]].values:
            if len(row)>=10 and isinstance(row[2],str) and isinstance(row[9],str) and row[9].startswith("https://"):
                source_urls[row[2]]=row[9]
    files=sorted(p for p in root.rglob("*") if p.suffix.lower() in {".pdf",".html",".docx"})
    for path in files:
        rel=path.relative_to(root).as_posix();fingerprint=sha256(path);source_id=fingerprint[:24]
        progress("campus",path.name)
        scan = None
        if path.suffix==".pdf":
            sections=[{"page":i+1,"text":p.extract_text() or ""} for i,p in enumerate(PdfReader(path).pages)]
            structured=path.with_suffix(".structured.json")
            if not any(s["text"].strip() for s in sections) and structured.exists():
                scan=json.loads(structured.read_text(encoding="utf-8"))
                if scan.get("sha256")!=fingerprint or scan.get("format")!="reviewed-scan-curriculum-1" or len(scan["pages"])!=len(sections):raise ValueError("扫描方案的结构化副本与原件不一致")
                sections=scan["pages"]
        elif path.suffix==".html":
            parser=PlainHTML();parser.feed(path.read_text(encoding="utf-8-sig"));sections=[{"page":1,"text":parser.value()}]
        else:
            doc=Document(path);sections=[{"page":1,"text":"\n".join(p.text for p in doc.paragraphs)+"\n"+"\n".join("\t".join(c.text for c in row.cells) for table in doc.tables for row in table.rows)}]
        kind="curriculum" if rel.startswith("01_") else "syllabus" if rel.startswith("02_") else "enrollment" if rel.startswith("03_") else "outcomes" if rel.startswith("04_") else "resources" if rel.startswith("05_") else "regional" if "北京地区行业" in rel else "reform"
        source={"id":source_id,"filename":path.name,"relative_path":rel,"sha256":fingerprint,"kind":kind,"pages":len(sections),"url":source_urls.get(rel,""),
                "program_type":"双培" if "双培" in rel else "普通本科" if "普通本科" in rel else "见原文范围"}
        sources.append(source)
        for section in sections:
            if section["text"].strip():passages.append({"id":source_id+":"+str(section["page"]),"source_id":source_id,"page":section["page"],"text":section["text"][:50000],"kind":kind,"method":section.get("method","source_text")})
        if re.match(r"软件工程_202[34]级普通本科培养方案及课程表\.pdf",path.name):
            version=int(re.search(r"202[34]",path.name)[0]);courses,minimum=courses_from_pages(sections,source_id,version)
            plans.append({"version":version,"program_type":"普通本科","major":"软件工程","major_code":"080902","minimum_credits":minimum,"courses":courses,"source_id":source_id,
                          "uncoded_requirements":"科研课堂、跨学科、美育、劳动等原表无独立课程代码的要求另见原文；列示选修课程不是全部必修。"})
        if path.name=="计算机科学与技术_2024级普通本科培养方案及课程表.pdf":
            if not scan:raise ValueError("计算机扫描培养方案需先完成本地OCR和网格校验，不用空文本当作完整课程表")
            if any(c["source_id"]!=source_id or c["hours"]!=c["theory_hours"]+c["experiment_hours"]+c["practice_hours"] for c in scan["courses"]):raise ValueError("扫描课程来源或学时不一致")
            comparison_plans.append({"version":2024,"program_type":"普通本科","major":"计算机科学与技术","major_code":"080901","minimum_credits":scan["review"]["minimum_credits"],
                "courses":scan["courses"],"source_id":source_id,"source_conflicts":scan["review"]["source_conflicts"],"association_matrix":scan["review"]["association_matrix"],
                "uncoded_requirements":scan["uncoded_requirements"],"review_note":scan["review"]["review_method"]})
        if kind=="syllabus" and path.suffix==".pdf":
            body="\n".join(s["text"] for s in sections)
            codes=sorted(set(re.findall(r"\bB[A-Z0-9]{8,10}\b",body)))
            syllabi.append({"source_id":source_id,"filename":path.name,"codes":codes,"applies_to":"按代码与适用版本核对；同名课程不自动认定为同版大纲"})
    plans.sort(key=lambda p:p["version"])
    if len(plans)!=2 or any(p["minimum_credits"] is None or len(p["courses"])<60 for p in plans):raise ValueError("普通本科方案未完整识别，不能用双培或课程介绍替换")
    changes=compare_plans(plans[0]["courses"],plans[1]["courses"])
    admissions=[];outcomes=[];population_background=[]
    for path in root.rglob("*.csv"):
        with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
        if "招生在校毕业" in path.name:
            admissions=[{**r,"can_anchor_major_actual_intake":False,"interpretation":"保持原指标/总体/时点；全校人数、生源公示和北京大类计划不能替代软件工程实际招生"} for r in rows]
        elif "两专业本科毕业去向" in path.name:
            for r in rows:
                n=int(r["毕业生总数"]);study=int(r["国内升学（含二学位）"]);abroad=int(r["出国境"]);work=int(r["就业"]);unknown=int(r["未就业"])
                if study+abroad+work+unknown!=n:raise ValueError("校级去向摘录人数不守恒")
                destination=(n-unknown)/n
                if abs(destination*100-float(r["原表指标值（含升学）"].rstrip('%')))>0.015:raise ValueError("去向人数与报告比例不一致")
                outcomes.append({"cohort":int(r["毕业届别"]),"major":r["专业"],"college":r["学院"],"graduates":n,"domestic_study":study,"abroad":abroad,"employed":work,"unresolved":unknown,
                                 "destination_rate":destination,"employed_share":work/n,"cutoff":r["统计截止日"],"original_label":r["原表指标名称"],"original_value":r["原表指标值（含升学）"],"source_url":r["来源"],"page_reference":r["原表位置"],
                                 "interpretation":"包含升学的去向落实，与直接就业人数占比不同；不补造后续年度或专业薪资。"})
        elif "全校本科就业口径" in path.name:population_background=rows
    result={"institution":"北京航空航天大学","region":"北京","primary_major":"软件工程","comparison_major":"计算机科学与技术","sources":sources,"passages":passages,"plans":plans,"course_changes":changes,
            "comparison_plans":comparison_plans,"syllabi":syllabi,"admissions_evidence":admissions,"school_outcomes":outcomes,"school_background":population_background,
            "boundaries":["普通本科与双培分别保存；软件工程主案例与计算机科学与技术普通本科对照各自保留课程结构。","学校/学院/专业、大类北京计划、实际入学和毕业数不混算。","校级就业为可选增强；两届数据不拼接全校口径制造连续专业序列。","课程标题只作检索线索；公开旧版大纲需核对代码与适用版本。"]}
    primary = plans[-1]
    source = next(s for s in sources if s["id"] == primary["source_id"])
    result["association_matrix"] = read_associations(root/source["relative_path"], source, primary["courses"])
    write_json(output/"campus.json",result)
    return result
