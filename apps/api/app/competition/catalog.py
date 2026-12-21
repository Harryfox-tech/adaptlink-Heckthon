"""Portable evidence catalog and deterministic queries; no school-outcome gate."""
from __future__ import annotations

import hashlib
import json
import math
import re

from .research import FACT_COLUMNS, SKILLS, market_query
from .market_profiles import DIGITAL, plan_profiles, select_market

FORMAT = "adaptlink-research-1"
MAX_BYTES = 40 * 1024 * 1024


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def fingerprint(value):return hashlib.sha256(encode(value)).hexdigest()


def validate(value: dict, *, _market_profile: bool = False) -> dict:
    """Check structural/count integrity, not scientific validity of imported claims."""
    if not isinstance(value,dict) or value.get("format")!=FORMAT:raise ValueError("请选择 AdaptLink 研究资料包，不是原始 ZIP 或分析参数文件")
    if not all(k in value for k in ("market","campus","reference","corpus")):raise ValueError("研究包缺少岗位、学校、参考或原文索引")
    m=value["market"];c=value["campus"];r=value["reference"]
    def objects(items,limit):
        if not isinstance(items,list) or len(items)>limit or any(not isinstance(i,dict) for i in items):raise ValueError("资料列表超限或含有无效对象")
    def number(n):return type(n) in (int,float) and math.isfinite(n) and n>=0
    def course(c):
        if not all(k in c for k in ("course_id","name","credits","hours","theory_hours","experiment_hours","practice_hours","source_id","page")):raise ValueError("课程缺少代码、学时或原件定位")
        partial=c.get('source_hour_scheme')=='partial'
        if not all(number(c[k]) for k in ('credits','hours')) or not all(number(c[k]) or (partial and c[k] is None) for k in ('theory_hours','experiment_hours','practice_hours')) or not isinstance(c["name"],str) or not isinstance(c["course_id"],str) or type(c["page"]) is not int or c["page"]<1:raise ValueError("课程字段无效")
        known=sum(c[k] or 0 for k in ("theory_hours","experiment_hours","practice_hours"))
        if (not partial and c['hours']!=known) or known>c['hours']:raise ValueError("课程学时不守恒")
    if not isinstance(m,dict) or m.get("fact_columns")!=FACT_COLUMNS:raise ValueError("岗位统计列不受支持")
    if "profile" in m:
        definition=m["profile"]
        if not isinstance(definition,dict) or not isinstance(definition.get("id"),str) or not isinstance(definition.get("label"),str) or not 2<=len(definition["label"])<=100 or not isinstance(definition.get("majors"),list) or len(definition["majors"])>30 or any(not isinstance(x,str) for x in definition["majors"]):raise ValueError("岗位专项名称或适用专业元数据无效")
    if not all(k in m for k in ("city","rules","sources","date_range","partial_years")) or not isinstance(m["city"],str) or not isinstance(m["rules"],dict) or any(not isinstance(v,str) for v in m["rules"].values()) or not isinstance(m["sources"],list) or len(m["date_range"])!=2:raise ValueError("岗位范围或规则不完整")
    if not isinstance(m.get("skills"),list) or not 1<=len(m["skills"])<=48:raise ValueError("术语词表超限")
    if len({s["id"] for s in m["skills"]})!=len(m["skills"]):raise ValueError("术语编号重复")
    for i,s in enumerate(m["skills"]):
        if not re.fullmatch(r"[a-z0-9_]{1,40}",s["id"]) or s.get("bit")!=1<<i or not isinstance(s.get("label"),str):raise ValueError("术语定义无效")
    edges=m.get("salary_edges",[])
    if len(edges)<2 or any(type(n) not in (int,float) or not math.isfinite(n) for n in edges) or edges[0]!=0 or edges!=sorted(set(edges)):raise ValueError("薪资分箱无效")
    if type(m.get("start_year")) is not int or type(m.get("end_year")) is not int or not 1990<=m["start_year"]<=m["end_year"]<=2100:raise ValueError("年份范围无效")
    if not isinstance(m.get("families"),list) or not 1<=len(m["families"])<=20:raise ValueError("岗位分类无效")
    facts=m.get("facts",[])
    if not isinstance(facts,list) or not facts or len(facts)>250000:raise ValueError("统计事实为空或超限")
    keys=set();total=0
    for row in facts:
        if not isinstance(row,list) or len(row)!=9 or any(type(v) is not int for v in row):raise ValueError("统计事实必须为九列整数")
        y,f,s,b,e,skills,salary,q,n=row
        if not (m["start_year"]<=y<=m["end_year"] and 0<=f<len(m["families"]) and s in (1,2,3) and b in (0,1) and e in range(4) and 0<=skills<1<<len(m["skills"]) and 0<=salary<=len(edges) and q in range(8) and 1<=n<=100000000):raise ValueError("统计事实超出定义范围")
        if bool(q&1)!=(salary==0):raise ValueError("薪资缺失标志与分箱冲突")
        key=tuple(row[:-1])
        if key in keys:raise ValueError("聚合键重复")
        keys.add(key);total+=n
    counts=m.get("counts",{})
    if total!=counts.get("unique_ads") or counts.get("eligible_before_dedup",0)-total!=counts.get("exact_duplicates") or counts.get("city_window_raw",0)<counts.get("eligible_before_dedup",0) or counts.get("exact_duplicates",-1)<0:raise ValueError("岗位总数与去重审计不守恒")
    if not isinstance(m.get("examples"),list) or len(m["examples"])>1000:raise ValueError("岗位证据样本无效")
    for e in m["examples"]:
        if not all(k in e for k in ("id","title","company","text","source_record","source_file","year","family","source_mask","education","experience","excerpts","posted_at","omitted_characters")) or type(e["source_record"]) is not int or e["source_record"]<1:raise ValueError("岗位样本缺少原始记录定位")
        if any(not isinstance(e[k],str) for k in ("id","title","company","text","source_file","education","experience","posted_at")) or len(e["text"])>8000 or type(e["year"]) is not int or type(e["family"]) is not int or not 0<=e["family"]<len(m["families"]) or e["source_mask"] not in (1,2,3):raise ValueError("岗位证据字段无效")
        objects(e["excerpts"],48)
        if any(not isinstance(q.get("skill_id"),str) or not isinstance(q.get("quote"),str) for q in e["excerpts"]):raise ValueError("岗位原文片段无效")
    if not isinstance(c,dict) or not all(k in c for k in ("institution","primary_major","region","plans","school_outcomes","sources","boundaries","course_changes")):raise ValueError("学校资料元数据不完整")
    objects(c["plans"],20)
    objects(c.get("comparison_plans",[]),20)
    if not c["plans"]:raise ValueError("没有可用培养方案")
    for plan in c["plans"]+c.get("comparison_plans",[]):
        missing_minimum=plan.get("minimum_credits") is None and plan.get("minimum_credits_status")=="not_provided"
        if not all(k in plan for k in ("version","major","program_type","minimum_credits","courses")) or type(plan["version"]) is not int or (not missing_minimum and not number(plan["minimum_credits"])):raise ValueError("培养方案版本或学分无效")
        objects(plan["courses"],3000)
        codes=set()
        for item in plan["courses"]:
            course(item)
            if item["course_id"] in codes:raise ValueError("课程代码重复")
            codes.add(item["course_id"])
    matrices=[c["association_matrix"]] if c.get("association_matrix") else []
    matrices.extend(p["association_matrix"] for p in c.get("comparison_plans",[]) if p.get("association_matrix"))
    for matrix in matrices:
        objects(matrix["rows"],1000);objects(matrix["outcomes"],30)
        ids={o["id"] for o in matrix["outcomes"]}
        for row in matrix["rows"]:
            if not isinstance(row.get("name"),str) or not row.get("outcome_ids") or not set(row["outcome_ids"])<=ids or len(row["outcome_ids"])!=len(set(row["outcome_ids"])):raise ValueError("毕业要求关联行无效")
        if any(o["mapped_rows"]!=sum(o["id"] in r["outcome_ids"] for r in matrix["rows"]) for o in matrix["outcomes"]):raise ValueError("毕业要求关联计数不一致")
    objects(c["course_changes"],6000)
    for change in c["course_changes"]:
        if not all(k in change for k in ("type","before","after","fields")):raise ValueError("课程变动记录无效")
        for item in (change["before"],change["after"]):
            if item is not None:course(item)
    if not isinstance(r,dict) or not isinstance(r.get("rows"),list) or len(r["rows"])>10000:raise ValueError("全国参照表无效")
    for row in r["rows"]:
        if row.get("metric") not in r["metrics"] or type(row.get("value")) not in (int,float) or not math.isfinite(row["value"]) or not row.get("sources"):raise ValueError("参照值缺少数值或来源")
        objects(row["sources"],20)
        for source in row["sources"]:
            if not all(k in source for k in ("filename","sha256","page","table","quote")):raise ValueError("参照值缺少原件定位")
    case=value.get("case_analysis",{})
    if not isinstance(case,dict):raise ValueError("案例分析格式无效")
    for key in ("pathways","implementation","risks"):
        objects(case.get(key,[]),100)
    for path in case.get("pathways",[]):
        if not all(k in path for k in ("id","label","elective_credits","groups","limitation")):raise ValueError("课程组合草案格式无效")
        objects(path["groups"],20)
        for group in path["groups"]:
            if not all(k in group for k in ("label","credits","courses")):raise ValueError("选修组格式无效")
            objects(group["courses"],200)
            for item in group["courses"]:course(item)
            if sum(c["credits"] for c in group["courses"])!=group["credits"]:raise ValueError("选修组学分不守恒")
    corpus=value["corpus"]
    if not isinstance(corpus,list) or len(corpus)>15000:raise ValueError("原文索引超限")
    ids=set()
    for p in corpus:
        if not all(k in p for k in ("id","source_id","filename","page","kind","sha256","text","method")) or not isinstance(p["text"],str) or len(p["text"])>8000 or not re.fullmatch(r"[0-9a-f]{64}",p["sha256"]):raise ValueError("原文缺少页码、指纹或超出长度")
        if p["id"] in ids:raise ValueError("原文片段编号重复")
        ids.add(p["id"])
    if _market_profile:return value
    profiles=value.get("market_profiles",{})
    if not isinstance(profiles,dict) or len(profiles)>8:raise ValueError("岗位专项数量无效")
    for key,market in profiles.items():
        if not re.fullmatch(r"[a-z_]{2,30}",key) or key=="digital" or not isinstance(market,dict) or market.get("profile",{}).get("id")!=key:raise ValueError("岗位专项标识无效")
        # Reuse the exact market integrity checks; suppress nested profiles.
        validate({**value,"market":market,"market_profiles":{}},_market_profile=True)
    plans=c["plans"]+c.get("comparison_plans",[])
    identities=[(p["major"],p["version"],p["program_type"],p.get("source_id")) for p in plans]
    if len(identities)!=len(set(identities)):raise ValueError("培养方案身份重复")
    for plan in plans:
        if "market_profile_ids" in plan and (not isinstance(plan["market_profile_ids"],list) or not 1<=len(plan["market_profile_ids"])<=8 or any(not isinstance(x,str) for x in plan["market_profile_ids"])):raise ValueError("培养方案的岗位专项列表无效")
        if not set(plan_profiles(plan))<={"digital",*profiles}:raise ValueError("培养方案引用了不存在的岗位专项")
    return value


def metadata(pack: dict) -> dict:
    m=pack["market"];c=pack["campus"]
    return {"digest":fingerprint(pack),"format":FORMAT,"built_at":pack.get("built_at"),"input_origin":pack.get("input_origin","structured_catalog"),"institution":c["institution"],"major":c["primary_major"],"region":c["region"],
            "market":{k:m[k] for k in ("city","start_year","end_year","counts","partial_years","families","rules","sources","date_range")},
            "plans":[{k:p[k] for k in ("version","major","program_type","minimum_credits")} | {"source_id":p.get("source_id"),"market_profile_ids":plan_profiles(p),"coded_rows":len(p["courses"]),"structural_adjustments_allowed":p.get("structural_adjustments_allowed",True)} for p in c["plans"]],
            "comparison_plans":[{k:p[k] for k in ("version","major","program_type","minimum_credits")} | {"source_id":p.get("source_id"),"market_profile_ids":plan_profiles(p),"coded_rows":len(p["courses"])} for p in c.get("comparison_plans",[])],
            "market_profiles":[DIGITAL,*[{**m["profile"],"counts":m["counts"],"families":m["families"]} for m in pack.get("market_profiles",{}).values()]],
            "program_readiness":c.get("program_readiness",[]),
            "passages":len(pack["corpus"]),"source_documents":len({p["sha256"] for p in pack["corpus"]}),"reference_rows":len(pack["reference"]["rows"]),"boundaries":c["boundaries"]}


def query(pack: dict, scope: dict, *, decisions=True, include_movement=False) -> dict:
    market=select_market(pack,scope.get("market_profile"))
    result=market_query(market,scope,signals=decisions or include_movement)
    profile_id=scope.get("market_profile") or "digital"
    eligible=[p for p in pack["campus"]["plans"]+pack["campus"].get("comparison_plans",[]) if profile_id in plan_profiles(p)]
    if not eligible:raise ValueError("没有与该岗位专项对应的培养方案")
    latest=max(eligible,key=lambda p:p["version"])
    if scope.get("curriculum_source_id"):
        matches = [p for p in eligible if p.get("source_id") == scope["curriculum_source_id"]]
        if len(matches) != 1:
            raise ValueError("在当前岗位专项中无法唯一定位所选培养方案")
        latest = matches[0]
    # This is deliberately a title lookup, not a semantic curriculum-coverage score.
    for s in result["skills"]:
        pattern=next((x.get("pattern") for x in market["skills"] if x["id"]==s["id"]),None) or KNOWN_PATTERNS.get(s["id"],re.escape(s["label"]))
        s["course_titles"]=[{k:c[k] for k in ("course_id","name","credits","hours","source_id","page")} for c in latest["courses"] if re.search(pattern,c["name"],re.I | re.ASCII)]
        if "comparison_plans" in pack["campus"]:
            s["comparison_course_titles"]=[{k:c[k] for k in ("course_id","name","credits","hours","source_id","page")} | {"major":p["major"],"version":p["version"],"program_type":p["program_type"]} for p in eligible if p is not latest for c in p["courses"] if re.search(pattern,c["name"],re.I | re.ASCII)]
    result["market_profile"]=market.get("profile",DIGITAL)
    result["curriculum_version"]=latest["version"]
    if decisions:
        from .skill_decisions import curriculum_decisions
        result["decision"] = curriculum_decisions(pack, latest, market, result)
    if include_movement:
        from .skill_decisions import demand_movement
        result["demand_movement"] = demand_movement(market, result)
    if decisions or include_movement:
        del result["signals"]
        del result["_year_masks"]
    result["interpretation"]="广告术语提及比例与课程标题线索对照；标题未命中不等于未教学，命中不等于学生掌握。不同渠道、年份覆盖不均，不据广告数推算全市场需求或直接招生人数。"
    return result


KNOWN_PATTERNS={s[0]:s[2] for s in SKILLS}


def search(pack: dict, text: str, kind: str="all") -> list[dict]:
    text=text.strip()
    if not 2<=len(text)<=80:raise ValueError("请输入 2—80 字的检索词，多个词用空格分开")
    terms=list(dict.fromkeys(text.lower().split()))[:5]
    matches=[]
    for p in pack["corpus"]:
        if kind!="all" and p["kind"]!=kind:continue
        body=p["text"].lower();hits=[term for term in terms if term in body]
        if not hits:continue
        score=sum(min(body.count(term),20) for term in hits)+10*sum(term in p["filename"].lower() for term in hits)
        pos=min(body.index(t) for t in hits);start=max(0,pos-180)
        matches.append((score,{k:p[k] for k in ("id","source_id","filename","page","kind","sha256","method")} | {"excerpt":p["text"][start:start+1400],"offset":p.get("offset",0)+start,"url":p.get("url","")}))
    matches.sort(key=lambda pair:(-pair[0],pair[1]["id"]))
    return [p for _,p in matches[:20]]


def campus_summary(pack):
    return {k:v for k,v in pack["campus"].items() if k not in ("passages",)} | {"case_analysis":{"pathways":[],"implementation":[],"risks":[],"remaining":[],**pack.get("case_analysis",{})}}


def brief(pack, scope, *, decisions=True, include_movement=False):
    return {"document_type":"evidence_research_brief","catalog_digest":fingerprint(pack),"market":query(pack,scope,decisions=decisions,include_movement=include_movement),
            "case_analysis":pack.get("case_analysis",{}),"boundaries":pack["campus"]["boundaries"],
            "notice":"研究阶段材料，尚非四项赛事交付物的最终提交版本。课程组合是待评审方案；不包含已证实的改革收益或模型精度。"}
