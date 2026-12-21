"""Source-based market research, independent of school outcomes and scenario parameters."""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

from .prepare import sha256, write_json

VERSION = "competition-research-1"
SKILLS = [
    ("python", "Python", r"\bpython\b"), ("java", "Java", r"\bjava\b"),
    ("cpp", "C/C++", r"c\+\+|c语言|c/c\+\+"), ("sql", "SQL", r"\bsql\b"),
    ("javascript", "JavaScript", r"\bjavascript\b|\bjs\b"), ("typescript", "TypeScript", r"\btypescript\b"),
    ("go", "Go/Golang", r"\bgolang\b|go语言"), ("linux", "Linux", r"\blinux\b"),
    ("mysql", "MySQL", r"\bmysql\b"), ("postgres", "PostgreSQL", r"\bpostgres(?:ql)?\b"),
    ("redis", "Redis", r"\bredis\b"), ("database", "数据库", r"数据库"),
    ("react", "React", r"\breact\b"), ("vue", "Vue", r"\bvue\b"),
    ("spring", "Spring", r"\bspring(?:boot|cloud)?\b"), ("node", "Node.js", r"\bnode(?:\.js|js)\b"),
    ("docker", "Docker", r"\bdocker\b"), ("kubernetes", "Kubernetes", r"\bkubernetes\b|\bk8s\b"),
    ("cloud", "云计算", r"云计算|云原生"), ("distributed", "分布式系统", r"分布式"),
    ("algorithm", "算法", r"算法"), ("data_structure", "数据结构", r"数据结构"),
    ("machine_learning", "机器学习", r"机器学习|\bmachine learning\b"), ("deep_learning", "深度学习", r"深度学习|\bdeep learning\b"),
    ("pytorch", "PyTorch", r"\bpytorch\b"), ("tensorflow", "TensorFlow", r"\btensorflow\b"),
    ("nlp", "自然语言处理", r"自然语言处理|\bnlp\b"), ("vision", "计算机视觉", r"计算机视觉|图像处理|\bcomputer vision\b"),
    ("llm", "大模型", r"大模型|\bllm\b|大语言模型"), ("agent", "智能体", r"智能体|\bagent\b"),
    ("data_analysis", "数据分析", r"数据分析"), ("big_data", "大数据", r"大数据|\bspark\b|\bhadoop\b"),
    ("testing", "软件测试", r"软件测试|测试用例|测试开发|自动化测试"), ("delivery", "持续集成与交付", r"持续集成|持续交付|ci/cd|\bdevops\b"),
    ("security", "软件与网络安全", r"软件安全|网络安全|信息安全|漏洞"), ("network", "计算机网络", r"计算机网络|tcp/ip|http协议"),
    ("os", "操作系统", r"操作系统"), ("git", "Git", r"\bgit\b|版本控制"),
    ("requirements", "需求分析", r"需求分析|需求调研"), ("architecture", "系统设计", r"系统设计|架构设计|软件架构"),
    ("project", "项目管理", r"项目管理|软件项目管理"), ("agile", "敏捷开发", r"敏捷|\bscrum\b"),
    ("communication", "沟通", r"沟通"), ("teamwork", "团队协作", r"团队协作|团队合作"),
    ("english", "英语", r"英语|英文"), ("documentation", "技术文档", r"技术文档|文档编写"),
]
FAMILIES = ["开发与系统", "数据与智能", "质量与测试", "工程协作"]
SALARY_EDGES = [0, 3000, 5000, 8000, 10000, 15000, 20000, 30000, 50000, 100000, 200000]
FACT_COLUMNS = ["year", "family", "source_mask", "bachelor_mentioned", "experience_band", "skill_mask", "salary_bin", "quality_mask", "count"]
TITLE_PATTERN = r"软件|程序|前端|后端|全栈|java|python|golang|互联网|数据(分析|开发|工程|科学)|算法|机器学习|深度学习|人工智能|计算机|系统架构|devops|运维|网络安全|信息安全|嵌入式软件"
GENERIC_PATTERN = r"开发|测试|产品经理|项目经理"
BODY_PATTERN = r"python|java|sql|软件|计算机|c\+\+|接口|前端|后端|互联网|测试用例|敏捷|云计算"


def literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def vocabulary() -> list[dict]:
    return [{"id": code, "label": label, "pattern": pattern, "bit": 1 << i} for i, (code, label, pattern) in enumerate(SKILLS)]


def build_market(work: Path, output: Path, *, city="北京", start_year=2021, end_year=2026, profile: dict | None = None, progress=print) -> dict:
    import duckdb

    output.mkdir(parents=True, exist_ok=True)
    sources = []
    for name in ("listed", "graduate"):
        source_profile = json.loads((work / f"{name}-profile.json").read_text(encoding="utf-8"))
        source = work / "recruitment" / f"{name}-all.csv"
        sources.append({"dataset": name, "filename": source.name, "sha256": source_profile["sha256"], "raw_records": source_profile["records"], "bytes": source.stat().st_size})
    specification = {"version": VERSION, "city": city, "start_year": start_year, "end_year": end_year, "sources": sources}
    signature = hashlib.sha256(json.dumps(specification, sort_keys=True).encode()).hexdigest()
    meta = output / "build-state.json"
    state = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
    reuse = state.get("signature") == signature
    if not reuse:
        state = {"signature": signature, "stages": []}
    connection = duckdb.connect(str(output / "market-build.duckdb"))
    connection.execute("SET threads=4")
    connection.execute("SET memory_limit='4GB'")
    for index, source in enumerate(sources):
        table = f"raw_{index}"
        if table in state["stages"]:
            progress("reuse", table)
            continue
        progress("scan", source["filename"])
        path = str(work / "recruitment" / source["filename"])
        query = f'''CREATE OR REPLACE TABLE {table} AS
        SELECT * FROM (
          SELECT row_number() OVER () AS source_record, {1 << index} AS source_bit,
            "企业名称" AS company, "招聘岗位" AS title, "工作城市" AS city,
            "职位描述" AS description, "招聘发布日期" AS posted_at,
            try_cast(try_cast("招聘发布年份" AS DOUBLE) AS INTEGER) AS year,
            "最低月薪" AS salary_low_raw, "最高月薪" AS salary_high_raw,
            "学历要求" AS education, "要求经验" AS experience, "招聘人数" AS headcount_raw
          FROM read_csv(?, header=true, all_varchar=true, parallel=false, strict_mode=true, max_line_size=33554432)
        ) WHERE trim(city)=? AND year BETWEEN ? AND ?'''
        connection.execute(query, [path, city, start_year, end_year])
        state["stages"].append(table)
        write_json(meta, state)
    progress("normalize", city)
    connection.execute("""CREATE OR REPLACE TABLE scoped AS
      WITH source AS (SELECT * FROM raw_0 UNION ALL SELECT * FROM raw_1), clean AS (
        SELECT *, trim(coalesce(company,'')) AS clean_company, trim(coalesce(title,'')) AS clean_title,
          trim(coalesce(description,'')) AS body,
          try_cast(trim(posted_at) AS DATE) AS posted_date,
          try_cast(salary_low_raw AS DOUBLE) AS low, try_cast(salary_high_raw AS DOUBLE) AS high,
          regexp_extract(trim(coalesce(headcount_raw,'')), '^(\\d+)(?:\\.0)?\\s*人?$',1) AS heads
        FROM source)
      SELECT *, sha256(to_json([nfc_normalize(clean_company),nfc_normalize(clean_title),trim(city),
          coalesce(posted_date::VARCHAR,''),regexp_replace(nfc_normalize(body),'[[:space:]]+',' ','g'),
          coalesce(low::VARCHAR,''),coalesce(high::VARCHAR,''),coalesce(heads,''),trim(coalesce(education,'')),trim(coalesce(experience,'')),
          CASE WHEN clean_company='' OR posted_date IS NULL THEN source_bit::VARCHAR||':'||source_record::VARCHAR ELSE '' END])::VARCHAR) AS ad_key
      FROM clean""")
    scoped = connection.execute("SELECT count(*) FROM scoped").fetchone()[0]
    title_pattern = profile["title_pattern"] if profile else TITLE_PATTERN
    generic_pattern = profile["generic_pattern"] if profile else GENERIC_PATTERN
    body_pattern = profile["body_pattern"] if profile else BODY_PATTERN
    terms = profile["skills"] if profile else SKILLS
    families = profile["families"] if profile else FAMILIES
    family_patterns = profile["family_patterns"] if profile else [(1, '算法|数据|机器学习|深度学习|人工智能'), (2, '测试|质量'), (3, '产品经理|项目经理|项目管理|需求分析')]
    default_family = len(families)-1 if profile else 0
    family_sql = "CASE " + " ".join(f"WHEN regexp_matches(clean_title,{literal(pattern)},'i') THEN {index}" for index,pattern in family_patterns) + f" ELSE {default_family} END"
    eligible = f"""clean_title<>'' AND body<>'' AND posted_date IS NOT NULL AND year=year(posted_date)
      AND (regexp_matches(clean_title,{literal(title_pattern)},'i') OR
        (regexp_matches(clean_title,{literal(generic_pattern)},'i') AND regexp_matches(body,{literal(body_pattern)},'i')))"""
    if profile and profile.get("exclude_title_pattern"):
        eligible += f" AND NOT regexp_matches(clean_title,{literal(profile['exclude_title_pattern'])},'i')"
    connection.execute(f"""CREATE OR REPLACE TABLE eligible AS SELECT * FROM scoped WHERE {eligible}""")
    count = connection.execute("SELECT count(*) FROM eligible").fetchone()[0]
    connection.execute("""CREATE OR REPLACE TABLE canonical AS
      WITH ranked AS (SELECT *, row_number() OVER (PARTITION BY ad_key ORDER BY source_bit,source_record) AS rank,
        bit_or(source_bit) OVER (PARTITION BY ad_key) AS source_mask FROM eligible)
      SELECT * EXCLUDE(rank) FROM ranked WHERE rank=1""")
    unique = connection.execute("SELECT count(*) FROM canonical").fetchone()[0]
    if not unique:
        raise ValueError("所选范围没有合格岗位，未创建空结果冒充分析完成")
    skills = "+".join(f"CASE WHEN regexp_matches(body,{literal(pattern)},'i') THEN {1 << i} ELSE 0 END" for i, (_, _, pattern) in enumerate(terms))
    salary = "CASE WHEN low>0 AND high>=low AND isfinite(low) AND isfinite(high) THEN low/2+high/2 ELSE NULL END"
    bins = "CASE WHEN midpoint IS NULL THEN 0 " + " ".join(f"WHEN midpoint<{edge} THEN {i}" for i, edge in enumerate(SALARY_EDGES[1:], 1)) + f" ELSE {len(SALARY_EDGES)} END"
    connection.execute(f"""CREATE OR REPLACE TABLE annotated AS WITH labeled AS (
      SELECT *, {family_sql} AS family,
        CASE WHEN regexp_matches(coalesce(education,''),'本科|学士') THEN 1 ELSE 0 END AS bachelor_mentioned,
        CASE WHEN regexp_matches(coalesce(experience,''),'应届|无经验|无工作经验|校园|在校') THEN 1
          WHEN regexp_matches(coalesce(experience,''),'不限|不限制') THEN 2
          WHEN trim(coalesce(experience,''))='' THEN 0 ELSE 3 END AS experience_band,
        ({skills})::BIGINT AS skill_mask, {salary} AS midpoint,
        (CASE WHEN {salary} IS NULL THEN 1 ELSE 0 END + CASE WHEN heads='' THEN 2 ELSE 0 END
         + CASE WHEN low>high AND high>0 THEN 4 ELSE 0 END) AS quality_mask
      FROM canonical)
      SELECT *, {bins} AS salary_bin FROM labeled""")
    progress("aggregate", unique)
    facts = [list(row) for row in connection.execute("""SELECT year,family,source_mask,bachelor_mentioned,experience_band,skill_mask,salary_bin,quality_mask,count(*)
       FROM annotated GROUP BY ALL ORDER BY ALL""").fetchall()]
    columns = "ad_key,source_bit,source_record,clean_title,clean_company,body,posted_date::VARCHAR,year,family,source_mask,education,experience,skill_mask"
    samples = connection.execute(f"""SELECT {columns} FROM (SELECT *,row_number() OVER (PARTITION BY year,family,source_mask ORDER BY ad_key) AS n FROM annotated) WHERE n<=4 ORDER BY year DESC,family,n""").fetchall()
    examples = []
    for row in samples:
        key, bit, ordinal, title, company, body, posted, year, family, mask, education, experience, skill_mask = row
        excerpts = []
        for code, label, pattern in terms:
            match = re.search(pattern, body, re.I | re.ASCII)
            if match:
                excerpts.append({"skill_id": code, "quote": body[max(0, match.start()-60):min(len(body), match.end()+100)], "start": max(0, match.start()-60)})
        examples.append({"id": key, "source_dataset": sources[0 if bit==1 else 1]["dataset"], "source_file": sources[0 if bit==1 else 1]["filename"],
                         "source_record": ordinal, "title": title, "company": company, "posted_at": posted, "year": year, "family": family,
                         "source_mask": mask, "education": education or "", "experience": experience or "", "skill_mask": skill_mask,
                         "text": body[:8000], "omitted_characters": max(0,len(body)-8000), "excerpts": excerpts})
    date_range = connection.execute("SELECT min(posted_date)::VARCHAR,max(posted_date)::VARCHAR FROM annotated").fetchone()
    result = {**specification, "signature": signature, "build_library": "DuckDB " + duckdb.__version__, "fact_columns": FACT_COLUMNS,
              "facts": facts, "skills": [{"id":code,"label":label,"pattern":pattern,"bit":1<<i} for i,(code,label,pattern) in enumerate(terms)], "families": families, "salary_edges": SALARY_EDGES,
              "counts": {"city_window_raw": scoped, "eligible_before_dedup": count, "unique_ads": unique, "exact_duplicates": count-unique},
              "date_range": list(date_range), "partial_years": [2026] if start_year <= 2026 <= end_year else [],
              "examples": examples, "rules": {"title_pattern": title_pattern, "generic_pattern": generic_pattern, "body_confirmation": body_pattern,
              "dedup": "企业、标题、城市、日期、正文、薪资、人数、学历、经验的 NFC/空白规范化键；缺企业或日期时不跨记录合并；同一记录可保留两个来源。",
              "family": "岗位标题规则归类，非已验证职业分类模型", "skills": "原文术语提及，不代表必需程度、胜任能力或已验证的语义匹配。",
              "salary": "有完整有效区间的招聘月薪中点；中位区间按公开分箱估计，不是毕业生起薪。",
              "examples": "每个年份、岗位组与来源组合最多四个确定性证据样本；样本数不用于估计总体比例。"}}
    if sum(row[-1] for row in facts) != unique:
        raise ValueError("聚合计数与去重记录数不一致")
    if profile:
        result["profile"] = {k: profile[k] for k in ("id", "label", "majors")}
        result["rules"]["exclude_title_pattern"] = profile.get("exclude_title_pattern", "")
        result["rules"]["scope"] = "规则筛选的专项广告样本；不代表该专业所有就业方向，不同专项可能重叠且不可相加。"
        result["rules"]["family_patterns"] = json.dumps(family_patterns,ensure_ascii=False)
        result["signature"] = hashlib.sha256(json.dumps({"raw":signature,"profile":profile},sort_keys=True).encode()).hexdigest()
    write_json(output / (f"market-{profile['id']}.json" if profile else "market.json"), result)
    connection.close()
    return result


def market_selection(market: dict, scope: dict | None):
    scope = scope or {}
    first, last = int(scope.get("start_year",market["start_year"])), int(scope.get("end_year",market["end_year"]))
    if first > last or first < market["start_year"] or last > market["end_year"]:
        raise ValueError("查询年份超出当前资料包范围")
    family = scope.get("family")
    if family is not None and (type(family) is not int or family not in range(len(market["families"]))):
        raise ValueError("岗位组无效")
    source = scope.get("source", "all")
    if source not in {"all", "listed", "graduate"}:
        raise ValueError("来源无效")
    experience = scope.get("experience")
    if experience is not None and experience not in (0,1,2,3):
        raise ValueError("经验口径无效")
    def keep(row):
        year, fam, mask, bachelor, exp = row[:5]
        return first<=year<=last and (family is None or fam==family) and (source=="all" or mask & (1 if source=="listed" else 2)) and (not scope.get("bachelor_only") or bachelor==1) and (experience is None or exp==experience)
    return first, last, keep


def market_query(market: dict, scope: dict | None = None, *, signals=False) -> dict:
    scope = scope or {}
    first, last, keep = market_selection(market, scope)
    total, years, families, skills, salary, quality = 0, Counter(), Counter(), Counter(), Counter(), Counter()
    def salary_range(hist):
        n=sum(hist.values())
        if not n:return None
        targets=[(n+1)//2,(n+2)//2]; cumulative=0; chosen=[]
        for bucket,count in sorted(hist.items()):
            cumulative+=count
            while len(chosen)<2 and cumulative>=targets[len(chosen)]:chosen.append(bucket)
        lower=sum(market["salary_edges"][b-1] for b in chosen)/2
        upper=sum(market["salary_edges"][b] for b in chosen)/2 if all(b<len(market["salary_edges"]) for b in chosen) else None
        return {"low":lower,"high":upper,"n":n}
    year_salary = {}
    cells = Counter()
    for row in market["facts"]:
        if not keep(row):continue
        year,fam,mask,bachelor,exp,bits,bucket,q,n=row
        if signals:
            cells[year, fam, bits] += n
        total+=n;years[year]+=n;families[fam]+=n
        if bucket:
            salary[bucket]+=n;year_salary.setdefault(year,Counter())[bucket]+=n
        for index,item in enumerate(market["skills"]):
            if bits & (1 << index):skills[item["id"]]+=n
        for bit,label in [(1,"salary_unknown"),(2,"headcount_unknown"),(4,"salary_order")]:
            if q & bit:quality[label]+=n
    examples=[e for e in market["examples"] if keep([e["year"],e["family"],e["source_mask"],int("本科" in e["education"] or "学士" in e["education"]),1 if re.search("应届|无经验|无工作经验|校园|在校",e["experience"]) else 2 if re.search("不限|不限制",e["experience"]) else 0 if not e["experience"].strip() else 3])]
    skill_rows=[{"id":s["id"],"label":s["label"],"count":skills[s["id"]],"share":skills[s["id"]]/total if total else 0} for s in market["skills"]]
    result = {"scope":{**scope,"start_year":first,"end_year":last},"count":total,"salary_median_interval":salary_range(salary),"quality":dict(quality),
            "years":[{"year":y,"count":years[y],"partial":y in market["partial_years"],"salary_median_interval":salary_range(year_salary.get(y,{}))} for y in range(first,last+1)],
            "families":[{"index":i,"label":s,"count":families[i],"share":families[i]/total if total else 0} for i,s in enumerate(market["families"])],
            "skills":sorted(skill_rows,key=lambda s:(-s["count"],s["id"])),"examples":examples[:12],"example_count_in_pack":len(examples)}
    if signals:
        from .skill_decisions import market_signals
        result["signals"] = market_signals(cells, market["skills"], market["partial_years"], last)
        by_year = {}
        for (year, _, bits), count in cells.items():
            by_year.setdefault(year, Counter())[bits] += count
        result["_year_masks"] = by_year
    return result
