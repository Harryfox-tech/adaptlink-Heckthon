"""Add supplied BUAA programs and matching, reproducible demand subsets.

Run after the original build. Originals are read-only; output is a new catalog.
No analyst answers are required for the added programs.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.competition.campus import PlainHTML
from app.competition.catalog import MAX_BYTES, encode, metadata, validate
from app.competition.curriculum_intake import parse_native_plan
from app.competition.market_profiles import PROFILES
from app.competition.prepare import sha256, write_json
from app.competition.research import build_market
from app.competition.case_study import buaa_case, compiler_fingerprint


def intake(pack: dict, supplement: Path, math_pdf: Path) -> dict:
    import fitz
    import openpyxl
    from docx import Document

    campus=pack["campus"]
    source_map={s["sha256"]:s for s in campus["sources"]}
    corpus_hashes={p["sha256"] for p in pack["corpus"]}
    additions=[]
    for path in sorted(supplement.rglob("*")):
        if path.suffix.lower() not in {".pdf",".html",".docx"}:continue
        if "工科_计算机科学与技术及软件工程" in path.parts:continue  # preserved base, including reviewed scan
        additions.append((path,path.relative_to(supplement).as_posix()))
    additions.append((math_pdf,"理科_数学与应用数学/01_培养方案与完整课程表/"+math_pdf.name))
    readiness=[]
    for path,rel in additions:
        digest=sha256(path);sid=digest[:24]
        # Byte-identical copies of the same outcome report remain one source.
        if digest in corpus_hashes:continue
        if path.suffix==".pdf":
            document=fitz.open(path);pages=[{"page":i+1,"text":p.get_text()} for i,p in enumerate(document)];document.close()
        elif path.suffix==".html":
            parser=PlainHTML();parser.feed(path.read_text(encoding="utf-8-sig"));pages=[{"page":1,"text":parser.value()}]
        else:
            doc=Document(path);pages=[{"page":1,"text":"\n".join(p.text for p in doc.paragraphs)+"\n"+"\n".join("\t".join(c.text for c in row.cells) for t in doc.tables for row in t.rows)}]
        category=next((p[:2] for p in Path(rel).parts if re.match(r"0[1-6]_",p)),"06")
        kind={"01":"curriculum","02":"syllabus","03":"enrollment","04":"outcomes","05":"resources","06":"reform"}[category]
        url=""
        group=supplement/Path(rel).parts[0]
        index=group/"来源与缺项清单.xlsx"
        if index.exists():
            book=openpyxl.load_workbook(index,read_only=True,data_only=True)
            for sheet in book:
                for row in sheet.values:
                    if any(isinstance(v,str) and path.name in v for v in row):
                        url=next((v for v in row if isinstance(v,str) and v.startswith("https://")),"")
            book.close()
        source={"id":sid,"filename":path.name,"relative_path":rel,"sha256":digest,"kind":kind,"pages":len(pages),"url":url,"program_type":"按原件范围，禁止混用"}
        source_map[digest]=source
        for page in pages:
            for offset in range(0,len(page["text"]),8000):
                text=page["text"][offset:offset+8000]
                if not text.strip():continue
                pack["corpus"].append({"id":f"supp:{sid}:{page['page']}:{offset}","source_id":sid,"filename":path.name,"page":page["page"],"kind":"case_"+kind,"sha256":digest,"method":"source_text","text":text,"offset":offset,"url":url,"provenance":"2026-11-13用户补充原件；按专业、年级和培养类别分别保存"})
        corpus_hashes.add(digest)
        major=major_code=program_type=None;version=None;profiles=[]
        if path==math_pdf:
            major,major_code,version,program_type,profiles="数学与应用数学","070101",2024,"普通本科",["digital"]
        elif re.fullmatch(r"材料科学与工程_2024级(?:普通本科|材料智能设计实验班)培养方案及课程表\.pdf",path.name):
            major,major_code,version,profiles="材料科学与工程","080401",2024,["materials"]
            program_type="材料智能设计实验班" if "实验班" in path.name else "普通本科"
        elif re.fullmatch(r"应用物理学_202[12]级(?:普通本科|强基计划本科)培养方案及课程表\.pdf",path.name):
            major,major_code,version,profiles="应用物理学","070202",int(re.search(r"202[12]",path.name)[0]),["physical"]
            program_type="强基计划" if "强基" in path.name else "普通本科"
        if major:
            plan=parse_native_plan(pages,source_id=sid,major=major,major_code=major_code,version=version,program_type=program_type,market_profile_ids=profiles)
            if path==math_pdf:plan["market_scope_notice"]="仅评估面向数字岗位的专项路线，不代表数学专业全部就业与学术培养方向。"
            campus["comparison_plans"].append(plan)
            source["program_type"]=program_type
    campus["sources"]=list(source_map.values())
    for group in sorted(p for p in supplement.iterdir() if p.is_dir() and "计算机" not in p.name):
        major=group.name.split("_",1)[1]
        for path in group.rglob("*.csv"):
            with path.open(encoding="utf-8-sig",newline="") as stream:rows=list(csv.DictReader(stream))
            if "本科毕业去向摘录" not in path.name:continue
            for row in rows:
                label=row["原表专业/培养类别"]
                n=int(row["毕业生总数"]);study=int(row["国内升学（含二学位，依原表）"]);abroad=int(row["出国（境）"]);work=int(row["就业（原表）"]);unknown=int(row["未就业（原表）"])
                if n<=0 or sum((study,abroad,work,unknown))!=n:raise ValueError("专业去向摘录人数不守恒")
                rate=(n-unknown)/n
                if abs(rate*100-float(row["指标原值"].rstrip('%')))>0.015:raise ValueError("专业去向摘录比例与人数不一致")
                campus["school_outcomes"].append({"major":label,"cohort":int(row["毕业届别"]),"college":row["学院"],"graduates":n,"domestic_study":study,"abroad":abroad,"employed":work,"unresolved":unknown,"employed_share":work/n,"destination_rate":rate,"cutoff":row["统计截止"],"original_label":row["指标原名"],"original_value":row["指标原值"],"source_url":row["来源网址"],"page_reference":row["原PDF页"],"interpretation":"用户公开报告摘录；含升学的去向落实不等于直接就业；历史华罗庚数学班独立保存，不并入普通数学专业。"})
        plans=[p for p in campus["comparison_plans"] if p["major"]==major]
        readiness.append({"major":major,"status":"curriculum_ready" if plans else "partial_sources",
                          "plans":len(plans),"courses":sum(len(p["courses"]) for p in plans),
                          "missing":[] if plans else ["指定年级、指定培养类别的完整培养方案与课程学分学时表"],
                          "notice":"有课程输入可进行待评审方案生成；不等于独立质量与改革效果已验收。" if plans else "可检索介绍、历史资料和就业摘录；暂不编造现行课程调整。"})
    campus["program_readiness"]=readiness
    campus["boundaries"] += ["新增材料、物理按对应岗位专项分析；数学暂限数字岗位专项，不把专项广告样本视为专业全部就业市场。","同专业同年级普通、强基、实验班以原件指纹区分；英语、法学缺现行完整课程表时仅作证据研究。"]
    pack["built_at"]=datetime.now(timezone.utc).isoformat()
    pack["supplement"]={"format":"buaa-supplement-1","math_sha256":sha256(math_pdf),"archive_sha256":json.loads((supplement/"intake-manifest.json").read_text(encoding="utf-8"))["archive_sha256"]}
    return pack


def main():
    if hasattr(sys.stdout,"reconfigure"):sys.stdout.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser();parser.add_argument("work",type=Path);parser.add_argument("base",type=Path);parser.add_argument("supplement",type=Path);parser.add_argument("math",type=Path);parser.add_argument("output",type=Path);parser.add_argument("--reuse-market",action="store_true");args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    pack=json.loads(gzip.decompress(args.base.read_bytes()))
    pack["market_profiles"]={}
    for key,profile in PROFILES.items():
        cached=args.base.parent/f"market-{key}.json"
        market=json.loads(cached.read_text(encoding="utf-8")) if args.reuse_market and cached.exists() else build_market(args.work,args.base.parent,profile=profile,progress=lambda *x: print(*x,flush=True))
        pack["market_profiles"][key]=market
    pack=intake(pack,args.supplement,args.math)
    pack["case_analysis"]=buaa_case(pack["campus"],pack["reference"],pack["market"])
    pack["case_compiler_fingerprint"]=compiler_fingerprint()
    validate(pack);data=encode(pack)
    if len(data)>MAX_BYTES:raise ValueError("补充后资料包超过导入上限，需分包")
    (args.output/"adaptlink-research.json.gz").write_bytes(gzip.compress(data,mtime=0))
    write_json(args.output/"catalog-metadata.json",metadata(pack))
    write_json(args.output/"curriculum-intake-audit.json",[{"major":p["major"],"version":p["version"],"program_type":p["program_type"],"source_id":p["source_id"],"audit":p.get("intake_audit")} for p in pack["campus"]["comparison_plans"]])
    print(json.dumps({"bytes":len(data),"metadata":metadata(pack)},ensure_ascii=False),flush=True)


if __name__=="__main__":main()
