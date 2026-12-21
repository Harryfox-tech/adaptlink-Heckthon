"""Durable research catalogs; every query, source and export is owner/role scoped."""
from __future__ import annotations

import gzip
import csv
import ast
import io
import json
import uuid
import zipfile
import zlib
from collections import OrderedDict
from pathlib import Path
from threading import Lock

import psycopg
from psycopg.types.json import Jsonb

from app.competition import catalog
from app.services import adaptation_service as workspace
from app.services.decision_service import connect

DDL=(Path(__file__).resolve().parents[2]/"migrations"/"007_competition_research.sql").read_text(encoding="utf-8")
_skill_models = OrderedDict()
_skill_models_lock = Lock()


def decode(content):
    if len(content)>catalog.MAX_BYTES:raise ValueError("研究资料包超过 40 MB")
    try:
        if content.startswith(b"\x1f\x8b"):
            with gzip.GzipFile(fileobj=io.BytesIO(content)) as stream:content=stream.read(catalog.MAX_BYTES+1)
        if len(content)>catalog.MAX_BYTES:raise ValueError("解压后的研究包超过 40 MB")
        value=json.loads(content,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("不支持非有限数值")))
        return catalog.validate(value)
    except (TypeError,KeyError,AttributeError,IndexError,UnicodeError,json.JSONDecodeError,RecursionError,EOFError,OSError,zlib.error) as exc:
        raise ValueError("研究包格式不完整或已损坏，请重新构建并导入") from exc


def upload(owner,role,content):
    pack=decode(content);meta=catalog.metadata(pack);payload=gzip.compress(catalog.encode(pack),mtime=0)
    try:
        with connect() as conn:
            conn.execute(DDL)
            conn.execute("INSERT INTO app_research_catalogs(owner_id,role,digest,metadata,payload) VALUES (%s,%s,%s,%s,%s) ON CONFLICT(owner_id,role,digest) DO UPDATE SET activated_at=NOW()",(owner,role,meta["digest"],Jsonb(meta),payload))
    except psycopg.Error as exc:raise workspace.WorkspaceStorageError("研究资料保存失败；原资料和简报未被覆盖。") from exc
    return state(owner,role)


def state(owner,role):
    try:
        with connect() as conn:
            conn.execute(DDL)
            row=conn.execute("SELECT metadata FROM app_research_catalogs WHERE owner_id=%s AND role=%s ORDER BY activated_at DESC,digest LIMIT 1",(owner,role)).fetchone()
            briefs=conn.execute("SELECT id,catalog_digest,scope,created_at FROM app_research_briefs WHERE owner_id=%s AND role=%s ORDER BY created_at DESC,id LIMIT 20",(owner,role)).fetchall()
        return {"storage_available":True,"catalog":row[0] if row else None,"briefs":[{"id":b[0],"catalog_digest":b[1],"scope":b[2],"created_at":b[3].isoformat()} for b in briefs],"message":""}
    except (workspace.WorkspaceStorageError,psycopg.Error):
        return {"storage_available":False,"catalog":None,"briefs":[],"message":"研究存储暂不可用，请稍后重试；不会以空白资料覆盖原记录。"}


def load(owner,role,digest):
    try:
        with connect() as conn:
            conn.execute(DDL)
            row=conn.execute("SELECT payload FROM app_research_catalogs WHERE owner_id=%s AND role=%s AND digest=%s",(owner,role,digest)).fetchone()
        if not row:raise ValueError("当前账号没有这份研究资料包，请先读取或导入资料")
        return json.loads(gzip.decompress(bytes(row[0])))
    except psycopg.Error as exc:raise workspace.WorkspaceStorageError("研究资料读取失败，请稍后重试。") from exc


def query(owner,role,digest,scope):return catalog.query(load(owner,role,digest),scope,include_movement=True)


def select_skill_model(owner, role, digest, profile, market, scope):
    from app.competition import skill_pretrained
    key = owner, role, digest, profile, catalog.fingerprint(scope)
    with _skill_models_lock:
        if key in _skill_models:
            _skill_models.move_to_end(key)
            return _skill_models[key]
    selected = skill_pretrained.choose(profile, market, scope)
    with _skill_models_lock:
        _skill_models[key] = selected
        if len(_skill_models) > 32:
            _skill_models.popitem(last=False)
    return selected


def skill_inputs(owner, role, digest, profile, scope):
    from app.competition.market_profiles import select_market
    from app.competition import skill_pretrained
    if digest is None:
        if scope is not None:
            raise ValueError("按招聘资料筛选时需选择当前账号的资料包。")
        return skill_pretrained.standard_market(profile), skill_pretrained.seed(profile)
    market = select_market(load(owner, role, digest), profile)
    if scope is None:
        return market, None
    if scope.get("market_profile") not in (None, profile):
        raise ValueError("技能推断的岗位专项与研究范围不一致")
    return market, select_skill_model(owner, role, digest, profile, market, scope)


def job_skills(owner, role, digest, profile, description, scope=None, review=False):
    from app.competition.skill_model import predict_fitted
    from app.competition.skill_decisions import job_mentions
    market, selected = skill_inputs(owner, role, digest, profile, scope)
    mentions = job_mentions(market, description)
    result = {"mentions": mentions, "skills": [{k: s[k] for k in ("id", "label")} for s in market["skills"]]}
    if selected is not None:
        from app.services import skill_feedback_service as feedback
        space, shareable = feedback.cohort(market, profile, scope or {})
        model = feedback.available_model(owner, role, space, market=market, fitted=selected.fitted,
                                         exclude=feedback.learning.document_key(description),
                                         pretrained=selected.source == "pretrained")
        inference = predict_fitted(market, selected.fitted, mentions, feedback=model, review_pool=review)
        inference.update(selected.metadata())
        if review and model.metrics["status"] != "unavailable" and len(inference.get("review_candidates", [])) >= 2:
            try:
                inference["review"] = feedback.review_context(owner, role, space, description, inference, shareable)
            except workspace.WorkspaceStorageError:
                inference["review_unavailable"] = True
        result["inference"] = inference
    return result


def campus(owner,role,digest):return catalog.campus_summary(load(owner,role,digest))
def reference(owner,role,digest):return load(owner,role,digest)["reference"]
def search(owner,role,digest,text,kind):return {"items":catalog.search(load(owner,role,digest),text,kind),"method":"关键词检索，非语义模型评测"}


def passage(owner,role,digest,passage_id):
    pack=load(owner,role,digest)
    value=next((p for p in pack["corpus"] if p["id"]==passage_id),None)
    if not value:raise ValueError("未找到这段原文，请保持资料包版本一致")
    return value


def source_page(owner,role,digest,source_id,page):
    """Resolve a physical citation without assuming an intake-specific ID prefix."""
    pack=load(owner,role,digest)
    matches=sorted((p for p in pack["corpus"] if p["source_id"]==source_id and p["page"]==page),key=lambda p:p.get("offset",0))
    if not matches:raise ValueError("当前账号资料包中未找到该原件页")
    if len({p["sha256"] for p in matches})!=1:raise ValueError("原件标识与指纹冲突，请重新核对资料包")
    return {**matches[0],"text":"".join(p["text"] for p in matches)[:50000]}


def save_brief(owner,role,digest,scope):
    pack=load(owner,role,digest);result=catalog.brief(pack,scope,include_movement=True);item_id=uuid.uuid4().hex
    try:
        with connect() as conn:
            conn.execute(DDL)
            conn.execute("INSERT INTO app_research_briefs(id,owner_id,role,catalog_digest,scope,result) VALUES (%s,%s,%s,%s,%s,%s)",(item_id,owner,role,digest,Jsonb(scope),Jsonb(result)))
    except psycopg.Error as exc:raise workspace.WorkspaceStorageError("简报保存失败，请重试；未生成虚假的保存回执。") from exc
    return {"id":item_id,"catalog_digest":digest,"count":result["market"]["count"],"notice":result["notice"]}


def export(owner,role,item_id):
    try:
        with connect() as conn:
            conn.execute(DDL)
            row=conn.execute("SELECT catalog_digest,scope,result FROM app_research_briefs WHERE id=%s AND owner_id=%s AND role=%s",(item_id,owner,role)).fetchone()
    except psycopg.Error as exc:raise workspace.WorkspaceStorageError("简报导出失败，请稍后重试。") from exc
    if not row:raise ValueError("未找到当前账号的研究简报")
    pack=load(owner,role,row[0])
    return export_bundle(pack,row[1],row[2])


def export_bundle(pack,scope,result):
    """Replay uses standard Python only and the exact imported catalog/version."""
    from app.competition.case_study import compiler_fingerprint
    case_replay=bool(pack.get("case_compiler_fingerprint")==compiler_fingerprint() and pack.get("case_analysis",{}).get("followup_analysis"))
    out=io.BytesIO();root=Path(catalog.__file__).parent
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("catalog.json.gz",gzip.compress(catalog.encode(pack),mtime=0))
        z.writestr("scope.json",catalog.encode(scope));z.writestr("result.json",catalog.encode(result))
        if "decision" in result["market"]:
            from app.competition.skill_decisions import decision_markdown
            z.writestr("skill-decision.md", decision_markdown(result["market"]).encode("utf-8"))
        z.writestr("replay-scope.json",catalog.encode({"case_replay_enabled":case_replay,"notice":"只有案例编译器指纹一致时重算案例与报告；历史版本保留冻结结果并复算原研究查询。"}))
        if pack.get("case_analysis",{}).get("followup_analysis"):
            from app.competition.case_report import report
            z.writestr("analysis-report.md",report(pack).encode("utf-8"))
        campus=pack["campus"]
        course_rows=[];association_rows=[];conflicts=[]
        for plan in campus["plans"]+campus.get("comparison_plans",[]):
            for c in plan["courses"]:
                course_rows.append({"major":plan["major"],"version":plan["version"],"program_type":plan["program_type"],**c})
            matrix=plan.get("association_matrix")
            if plan["major"]==campus["primary_major"] and plan["version"]==max(p["version"] for p in campus["plans"]):matrix=campus.get("association_matrix")
            if matrix:
                labels={o["id"]:o["label"] for o in matrix["outcomes"]}
                for r in matrix["rows"]:
                    for outcome in r["outcome_ids"]:association_rows.append({"major":plan["major"],"version":plan["version"],"course_label":r["name"],"outcome":labels[outcome],"source_id":r["source_id"],"page":r["page"],"interpretation":matrix["interpretation"]})
            conflicts.extend({"major":plan["major"],"version":plan["version"],**c} for c in plan.get("source_conflicts",[]))
        for name,rows in (("courses",course_rows),("official-associations",association_rows),("source-conflicts",conflicts)):
            text=io.StringIO(newline="");fields=list(dict.fromkeys(k for row in rows for k in row))
            if fields:
                writer=csv.DictWriter(text,fieldnames=fields);writer.writeheader()
                for row in rows:
                    writer.writerow({k:"'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()})
            z.writestr("tables/"+name+".csv",("\ufeff"+text.getvalue()).encode("utf-8"))
        z.writestr("app/__init__.py","");z.writestr("app/competition/__init__.py","")
        for name in ("catalog.py","research.py","market_profiles.py","skill_decisions.py"):z.write(root/name,"app/competition/"+name)
        for name in ("case_study.py","case_followup.py","case_report.py","case_comparison.py"):z.write(root/name,"app/competition/"+name)
        # Freeze the exact pure trend functions used by the case, without importing
        # the full online optimization/contracts stack into a standard-library replay.
        trend_path=root.parent/"analysis"/"forecast.py"
        tree=ast.parse(trend_path.read_text(encoding="utf-8"))
        trend=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in {"prediction","calibrate"}]
        if len(trend)!=2:raise ValueError("趋势复算函数发生变化，需更新导出，不生成不完整支撑包")
        z.writestr("app/analysis/__init__.py","")
        z.writestr("app/analysis/forecast.py","from __future__ import annotations\n"+"\n\n".join(ast.unparse(node) for node in trend)+"\n")
        z.writestr("app/competition/prepare.py","import json, hashlib\ndef sha256(path): return hashlib.sha256(path.read_bytes()).hexdigest()\ndef write_json(path,value): path.write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')\n")
        z.writestr("run.py",'''import gzip,json
from pathlib import Path
from app.competition.catalog import validate,brief,fingerprint
root=Path(__file__).resolve().parent
pack=validate(json.loads(gzip.decompress((root/'catalog.json.gz').read_bytes())))
scope=json.loads((root/'scope.json').read_text(encoding='utf-8'))
expected=json.loads((root/'result.json').read_text(encoding='utf-8'))
actual=brief(pack,scope,decisions='decision' in expected['market'],include_movement='demand_movement' in expected['market'])
assert actual==expected,'FAIL: replay differs from exported result'
if 'decision' in actual['market']:
 from app.competition.skill_decisions import decision_markdown
 assert decision_markdown(actual['market'])==(root/'skill-decision.md').read_text(encoding='utf-8'),'FAIL: decision report differs'
if json.loads((root/'replay-scope.json').read_text(encoding='utf-8'))['case_replay_enabled']:
 from app.competition.case_study import buaa_case,compiler_fingerprint
 from app.competition.case_report import report
 assert compiler_fingerprint()==pack['case_compiler_fingerprint'],'FAIL: case compiler fingerprint differs'
 recomputed=buaa_case(pack['campus'],pack['reference'],pack['market'])
 assert recomputed==pack['case_analysis'],'FAIL: case sensitivity/proposals/outlook differ'
 assert report(pack)==(root/'analysis-report.md').read_text(encoding='utf-8'),'FAIL: report differs'
print('PASS',fingerprint(pack),actual['market']['count'])
''')
        z.writestr("README.md","# 研究支撑材料（非最终赛题报告）\n\n解压后运行 `python -S run.py`（Python 3.10+，标准库，无模型或数据库连接）。校验目录指纹并重算筛选、岗位术语比例与薪资中位区间，比较已保存简报。案例编译器指纹一致的新包还重算六口径敏感性、课程学时、两基线三情景四年收入及工作稿；编译器不同的历史包保留冻结案例，仅复算原查询，不冒充全案例重算。具体范围见 replay-scope.json。\n\n数据含用户提供的原文索引与有界岗位证据，不含完整原始招聘 CSV/PDF。完整重新建库需保留原件，依仓库 build_competition_research.py 和 build_competition_case.py 执行。原文提取/OCR、标题线索、全国参照均不证明改革因果收益；课程组合须评审；本包不替代最终四项交付物。\n")
    return out.getvalue()
