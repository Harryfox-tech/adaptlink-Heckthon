"""Extract named report metrics without relabeling them as school outcomes or starting salary."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .prepare import sha256, write_json

GROUPS={"工学","经济学","管理学","理学","文学","农学","医学","艺术学","法学","历史学","教育学","全国本科"}
TABLES=[(2023,60,"income_6m",[2022,2021,2020],"表4-1"),
        (2024,54,"income_6m",[2023,2022,2021],"表4-1"),
        (2026,54,"income_6m",[2025,2024,2023],"表4-1"),
        (2024,21,"destination_6m",[2023,2022,2021],"表2-6"),
        (2026,28,"destination_6m",[2025,2024,2023],"表2-5"),
        (2026,81,"relevance_6m",[2025,2024,2023],"表4-16")]
METRICS={"income_6m":{"label":"毕业半年后月收入","unit":"人民币元/月","note":"报告原值；不改称招聘月薪、入职起薪或学校薪资。"},
         "destination_6m":{"label":"毕业半年后毕业去向落实率","unit":"%","note":"保留报告定义，包含升学等去向，不改称直接就业人数占比。"},
         "relevance_6m":{"label":"毕业半年后工作与专业相关度","unit":"%","note":"报告调查指标，不是本校培养效果或平台能力评分。"}}


def parse_reference_table(text: str, cohorts: list[int]) -> dict[str,list[float]]:
    rows={}
    for line in text.splitlines():
        m=re.fullmatch(r"\s*([\u4e00-\u9fff]+)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)\s*",line)
        if m and m[1] in GROUPS:
            values=[float(m[i]) for i in (2,3,4)]
            if m[1] in rows and rows[m[1]]!=values:raise ValueError("表格中同名行数值冲突")
            rows[m[1]]=values
    if rows.keys()!=GROUPS:raise ValueError("参考表未完整读取十二个学科/全国行，不填补缺项")
    return rows


def build_reference(work: Path, output: Path) -> dict:
    from pypdf import PdfReader
    parsed={};documents={}
    for year,page,metric,cohorts,table in TABLES:
        path=work/"documents"/f"employment-report-{year}.pdf"
        if year not in documents:
            documents[year]={"reader":PdfReader(path),"sha256":sha256(path)}
        text=documents[year]["reader"].pages[page-1].extract_text() or ""
        if re.sub(r"\s+","",table) not in re.sub(r"\s+","",text):raise ValueError("报告表号与预期不一致")
        lines=text.splitlines()
        begin=next((i for i,line in enumerate(lines) if re.sub(r"\s+","",line).startswith(table)),None)
        if begin is None:raise ValueError("未找到独立表头，不能从正文提到的表号猜测数值")
        end=next((i for i in range(begin+1,len(lines)) if re.match(r"^\s*表\s*\d+\s*[-－—]\s*\d+",lines[i])),len(lines))
        rows=parse_reference_table("\n".join(lines[begin:end]),cohorts)
        for group,values in rows.items():
            for cohort,value in zip(cohorts,values):
                if metric!="income_6m" and not 0<=value<=100:raise ValueError("比例超出百分比范围")
                key=(metric,group,cohort)
                quote=next(line.strip() for line in text.splitlines() if re.match(re.escape(group)+r"\s+\d",line.strip()))
                reference={"filename":path.name,"publication_year":year,"sha256":documents[year]["sha256"],"page":page,"table":table,"quote":quote}
                if key in parsed:
                    if parsed[key]["value"]!=value:raise ValueError(f"跨报告同口径重叠年份数值冲突：{key}")
                    parsed[key]["sources"].append(reference)
                else:parsed[key]={"metric":metric,"group":group,"cohort":cohort,"value":value,"sources":[reference],"population_level":"national" if group=="全国本科" else "national_discipline",
                                  "review_status":"parsed_with_cross_report_overlap_checks"}
    # These four cells were checked against the rendered original pages, including
    # the 2025 report whose embedded character map is corrupt. Never use its text
    # extraction as numeric ground truth without that visual check.
    for publication,page,cohort,value,table in [(2023,69,2022,7056,"表4-9"),(2024,66,2023,7061,"表4-9"),(2025,61,2024,7092,"表4-7"),(2026,96,2025,7227,"表6-2")]:
        path=work/"documents"/f"employment-report-{publication}.pdf"
        fingerprint=documents[publication]["sha256"] if publication in documents else sha256(path)
        parsed[("income_6m","软件工程",cohort)]={"metric":"income_6m","group":"软件工程","cohort":cohort,"value":value,
          "population_level":"national_major","review_status":"cell_checked_against_rendered_original_2026-11-12",
          "sources":[{"filename":path.name,"publication_year":publication,"sha256":fingerprint,"page":page,"table":table,
                      "quote":f"软件工程 {value}","method":"visual_cell_transcription"}]}
    result={"metrics":METRICS,"rows":sorted(parsed.values(),key=lambda r:(r["metric"],r["group"],r["cohort"])),
            "interpretation":"全国调查的学科/全国参照；不是北航软件工程专业观测，不用于自动补齐学校缺失年份。"}
    write_json(output/"reference.json",result)
    return result


def build_source_corpus(work: Path, campus: dict) -> list[dict]:
    corpus=[]
    manifest=json.loads((work/"evidence-text"/"manifest.json").read_text(encoding="utf-8"))
    for doc in manifest["documents"]:
        raw=json.loads((work/"evidence-text"/doc["text_file"]).read_text(encoding="utf-8"))
        ocr={}
        for run in doc.get("ocr_runs",[]):
            for number in run["pages"]:ocr[number]=Path(run["directory"])/f"page-{number:04}.json"
        filename=Path(doc["source"]).name
        kind="national_report" if filename.startswith("employment-report-") else "industry_interpretation" if "provincial-documents" in doc["source"] else "provided_policy"
        for section in raw["sections"]:
            page=section.get("page",section.get("section"));text=section["text"]
            method="source_text"
            if page in ocr:
                value=json.loads(ocr[page].read_text(encoding="utf-8"));text=value["text"];method="ocr_unreviewed"
            if not text.strip():continue
            # Page/section identity remains intact; overlap chunks are not independent policy documents.
            for offset in range(0,len(text),8000):
                corpus.append({"id":doc["sha256"][:24]+":"+str(page)+":"+str(offset),"source_id":doc["sha256"][:24],"filename":filename,"page":page,
                               "kind":kind,"sha256":doc["sha256"],"method":method,"text":text[offset:offset+8000],"offset":offset,
                               "provenance":"赛方提供原件；产业解读与规划原文分别标注；OCR 内容待核对"})
    source_map={s["id"]:s for s in campus["sources"]}
    for p in campus["passages"]:
        source=source_map[p["source_id"]]
        for offset in range(0,len(p["text"]),8000):
            corpus.append({"id":"case:"+p["id"]+":"+str(offset),"source_id":source["id"],"filename":source["filename"],"page":p["page"],"kind":"case_"+p["kind"],
                           "sha256":source["sha256"],"method":p.get("method","source_text"),"text":p["text"][offset:offset+8000],"offset":offset,"url":source.get("url",""),
                           "provenance":"用户补充学校资料；保持普通/双培、专业/全校与年份口径"})
    return corpus
