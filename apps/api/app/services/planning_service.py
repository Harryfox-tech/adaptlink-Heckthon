"""Owner-scoped proposal jobs, persisted iterations and exact-task exports."""
from __future__ import annotations

import copy
import html
import hashlib
import io
import json
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from app.competition import catalog, planning
from app.core.config import get_settings
from app.services import adaptation_service as workspace
from app.services import research_service
from app.services.decision_service import POOL, SLOTS, connect

DDL = (Path(__file__).resolve().parents[2] / "migrations" / "008_research_planning_runs.sql").read_text(encoding="utf-8")
SELECT = "SELECT id,catalog_digest,input_digest,context,status,phase,progress,iterations,result,error,lease_until,created_at,updated_at FROM app_research_planning_runs"


def ensure(conn):
    conn.execute(research_service.DDL)
    conn.execute(DDL)


def present(row):
    status = row[4]
    if status == "running" and (row[10] is None or row[10] < datetime.now(timezone.utc)):
        status = "interrupted"
    return {"id": row[0], "catalog_digest": row[1], "input_digest": row[2], "request": row[3]["request"],
            "institution": row[3]["institution"], "region": row[3]["region"],
            "program_type":row[3]["plan"]["program_type"],
            "continuation":row[3].get('continuation'),
            "policy_sources": [{k: e[k] for k in ("id", "filename", "page", "method")} for e in row[3]["evidence"] if e.get("user_selected")],
            "has_demand_movement": any(e["id"] == "demand_movement" for e in row[3]["evidence"]),
            "input_coverage":None if not row[3].get('intake_audit') else {'course_count':sum(e['kind']=='course' for e in row[3]['evidence']),'unresolved_rows':len(row[3]['intake_audit'].get('unresolved_rows',[])),'notice':row[3]['intake_audit'].get('notice','')},
            "family_labels": [f["label"] for e in row[3]["evidence"] if e["id"] == "market" for f in e["facts"]["families"]],
            "scope": row[3]["scope"], "status": status, "phase": row[5], "progress": row[6],
            "iterations": row[7], "result": row[8], "error": row[9], "created_at": row[11].isoformat(), "updated_at": row[12].isoformat()}


def get(owner, role, run_id):
    with connect() as conn:
        ensure(conn)
        row = conn.execute(SELECT + " WHERE id=%s AND owner_id=%s AND role=%s", (run_id, owner, role)).fetchone()
    if row is None:
        raise ValueError("未找到当前账号的方案任务")
    return present(row)


def list_runs(owner, role):
    with connect() as conn:
        ensure(conn)
        rows = conn.execute(SELECT + " WHERE owner_id=%s AND role=%s ORDER BY created_at DESC,id LIMIT 12", (owner, role)).fetchall()
    items = []
    for row in rows:
        item = present(row)
        item["iteration_count"] = len(item.pop("iterations"))
        item.pop("result")
        items.append(item)
    return {"items": items}


def evidence(owner, role, run_id, evidence_id):
    with connect() as conn:
        ensure(conn)
        row = conn.execute("SELECT context FROM app_research_planning_runs WHERE id=%s AND owner_id=%s AND role=%s", (run_id, owner, role)).fetchone()
    if row:
        for item in row[0]["evidence"]:
            if item["id"] == evidence_id:
                return item
    raise ValueError("未找到当前账号这项任务中的证据")


def _live_context(owner, role, digest, scope, request):
    from app.services import skill_feedback_service as feedback
    def load_model(market, profile, scope):
        space, _ = feedback.cohort(market, profile, scope)
        selected = research_service.select_skill_model(owner, role, digest, profile, market, scope)
        return selected, feedback.available_model(owner, role, space, market=market, fitted=selected.fitted,
                                                  pretrained=selected.source == "pretrained")
    return planning.build_context(research_service.load(owner, role, digest), scope, request, feedback_loader=load_model)


def start(owner, role, digest, scope, request, request_key):
    context = _live_context(owner, role, digest, scope, request)
    return _start_context(owner,role,digest,context,request_key)


def _start_context(owner,role,digest,context,request_key,initial_rounds=None):
    context["require_content_review"]=True
    settings = get_settings()
    context["model_id"] = settings.openai_model
    signature = catalog.fingerprint(context)
    with connect() as conn:
        ensure(conn)
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("planning:" + role + ":" + owner,))
        versioned_key=request_key+':'+context['reviewer_version']
        previous = conn.execute(SELECT + " WHERE owner_id=%s AND role=%s AND request_key IN (%s,%s) ORDER BY created_at DESC LIMIT 1", (owner, role, request_key,versioned_key)).fetchone()
        if previous:
            if previous[1]==digest and previous[2]==signature:return present(previous),False
            prior=previous[3]
            # A retried identical user request returns its frozen evidence, even if
            # newer human labels have changed the live model in the meantime.
            if (previous[1] == digest and prior["request"] == context["request"] and prior["scope"] == context["scope"]
                    and prior.get("continuation") == context.get("continuation")
                    and prior.get("reviewer_version") == context.get("reviewer_version")
                    and context["request"].get("skill_focus")):
                return present(previous), False
            # A retry of a request made before skill diagnostics existed keeps its frozen result.
            if (previous[1] == digest and prior.get("reviewer_version") == context["reviewer_version"]
                    and not prior.get("skill_decision_version") and context.get("skill_decision_version")
                    and prior["request"] == context["request"] and prior.get("continuation") == context.get("continuation")
                    and not context["scope"].get("curriculum_source_id")
                    and prior["scope"] == {k:v for k,v in context["scope"].items() if k != "curriculum_source_id"}):
                return present(previous), False
            if prior.get('reviewer_version')!=context['reviewer_version'] and previous[1]==digest and prior['request']==context['request'] and prior['scope']==context['scope'] and prior.get('continuation')==context.get('continuation'):
                request_key=versioned_key
            else:
                raise workspace.WorkspaceConflict("该请求编号已用于另一份输入，请重新读取后创建新请求")
        if settings.ai_provider != "openai" or not settings.openai_api_key:
            raise ValueError("未配置可用成熟模型连接；不会生成模板方案。原研究查询仍可使用。")
        active = conn.execute("SELECT id FROM app_research_planning_runs WHERE owner_id=%s AND role=%s AND (status='queued' OR (status='running' AND lease_until>NOW())) LIMIT 1", (owner, role)).fetchone()
        if active:
            raise workspace.WorkspaceConflict("当前账号已有方案任务，请先查看进度")
        run_id = uuid.uuid4().hex
        conn.execute("INSERT INTO app_research_planning_runs(id,owner_id,role,request_key,catalog_digest,input_digest,context,iterations,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'queued')", (run_id, owner, role, request_key, digest, signature, Jsonb(context),Jsonb(initial_rounds or [])))
        row = conn.execute(SELECT + " WHERE id=%s", (run_id,)).fetchone()
    return present(row), True


def continue_run(owner,role,parent_id,goal,additional_iterations,request_key):
    if type(additional_iterations) is not int or not 1<=additional_iterations<=2:raise ValueError('单次可追加1—2轮修订，原选中版本另存为基线')
    with connect() as conn:
        ensure(conn)
        row=conn.execute(SELECT+' WHERE id=%s AND owner_id=%s AND role=%s',(parent_id,owner,role)).fetchone()
    if not row:raise ValueError('未找到当前账号的原分析任务')
    if not row[8]:raise ValueError('原任务尚未结束；请先读取进度或恢复任务')
    selected=row[8].get('selected_iteration')
    usable=[entry['iteration'] for entry in row[7] if entry['review']['valid']]
    if not selected and not usable:raise ValueError('原任务没有数值检查通过的候选；请先处理原始格式、来源或数值问题')
    parent=row[3];iteration=selected or usable[-1];candidate=copy.deepcopy(row[7][iteration-1]['candidate'])
    request={**parent['request'],'source_id':parent['plan'].get('source_id'),'max_iterations':additional_iterations+1,'goal':goal if goal is not None else parent['request']['goal']}
    context=_live_context(owner,role,row[1],parent['scope'],request)
    prior=row[7][iteration-1].get('quality_review',{}).get('review',{})
    needed={s['evidence_id'] for s in candidate.get('source_support',[])}
    for item in [*candidate.get('findings',[]),*candidate.get('courses',[])]:needed.update(item.get('evidence_ids',[]))
    if prior.get('valid'):
        for item in prior.get('checks',[]):needed.update(item.get('evidence_ids',[]))
    present_ids={e['id'] for e in context['evidence']}
    context['evidence'].extend(copy.deepcopy(e) for e in parent['evidence'] if e['id'] in needed and e['id'] not in present_ids)
    context['continuation']={'parent_run_id':parent_id,'parent_input_digest':row[2],'parent_selected_iteration':selected,'parent_baseline_iteration':iteration,
                             'baseline_candidate_digest':catalog.fingerprint(candidate),
                             'additional_iterations':additional_iterations,'notice':('第1轮沿用原选中候选并重新复核。' if selected else '第1轮沿用原数值检查通过但未完成内容复核的候选，不能继承为内容通过。')+'后续为本次追加修订；原任务和原输入不覆盖。'}
    from app.competition import planning_quality
    concerns={}
    unchanged={i['issue_id'] for i in prior.get('unchanged_resolution_claims',[])}
    protected={i['issue_id'] for i in prior.get('carried_issues',[]) if i['verdict']=='addressed' and i['issue_id'] not in unchanged} if prior.get('valid') else set()
    for issue in parent.get('continuation',{}).get('revision_requests',[]):
        if issue['id'] in protected:concerns[issue['criterion']]={**copy.deepcopy(issue),'tracking':'regression_guard'}
        elif issue['id'] in unchanged:concerns[issue['criterion']]={**copy.deepcopy(issue),'tracking':'unverified_prior_claim'}
    for issue in prior.get('checks',[]) if prior.get('valid') else []:
        value=planning_quality.candidate_location(candidate,issue.get('candidate_path',''))
        if issue['verdict']=='needs_revision' and value:
            concerns[issue['criterion']]={'id':catalog.fingerprint({'parent':parent_id,'issue':issue})[:16],'criterion':issue['criterion'],'basis':issue.get('basis'),'tracking':'open',
                             'candidate_path':issue['candidate_path'],'original_value':value,'explanation':issue['explanation'],'suggestion':issue['suggestion']}
    context['continuation']['revision_requests']=list(concerns.values())
    if len(catalog.encode(context))>256000:raise ValueError('追加修订的来源和问题记录超过单任务证据上限，请缩小原始分析范围后新建任务')
    seed={'iteration':1,'candidate':candidate,'review':planning.review(context,candidate),'generation_origin':'retained_parent','parent_run_id':parent_id,'parent_selected_iteration':selected,'parent_baseline_iteration':iteration}
    return _start_context(owner,role,row[1],context,request_key,[seed])


def resume(owner, role, run_id):
    with connect() as conn:
        ensure(conn)
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("planning:" + role + ":" + owner,))
        row = conn.execute(SELECT + " WHERE id=%s AND owner_id=%s AND role=%s FOR UPDATE", (run_id, owner, role)).fetchone()
        if row is None:
            raise ValueError("未找到当前账号的方案任务")
        if row[3].get("reviewer_version")!=planning.REVIEWER_VERSION or row[3].get("proposal_schema_digest")!=catalog.fingerprint(planning.Proposal.model_json_schema()):
            raise workspace.WorkspaceConflict("检查规则已更新，原任务和已保存轮次仍保留；请在当前资料包下新建任务，不能用新规则静默续算旧任务。")
        if present(row)["status"] not in ("queued", "failed", "interrupted"):
            raise workspace.WorkspaceConflict("任务正在运行或已经生成方案，无需恢复；改变要求请创建新任务")
        active = conn.execute("SELECT id FROM app_research_planning_runs WHERE owner_id=%s AND role=%s AND id<>%s AND (status='queued' OR (status='running' AND lease_until>NOW())) LIMIT 1", (owner, role, run_id)).fetchone()
        if active:
            raise workspace.WorkspaceConflict("当前账号还有其他方案任务，请先查看进度")
        conn.execute("UPDATE app_research_planning_runs SET status='queued',error=NULL,lease_token=NULL,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s", (run_id, owner, role))
    return get(owner, role, run_id)


def enqueue(owner, role, run_id):
    if not SLOTS.acquire(blocking=False):
        return False
    def task():
        try:
            execute(owner, role, run_id)
        finally:
            SLOTS.release()
    try:
        POOL.submit(task)
    except Exception:
        SLOTS.release()
        raise
    return True


class ModelGenerationFailure(ValueError):
    """User-safe diagnostics; never forward provider exception text."""


def audit_candidate(context,candidate):
    from app.competition.planning_quality import assess
    return assess(context,candidate,generate,computed_analysis=planning.review(context,candidate))


def generate(system, user):
    from app.services.agent_llm_service import _get_client
    settings = get_settings()
    client, error = _get_client()
    if client is None:
        raise ValueError("模型连接不可用；资料和已检查轮次已保存，可恢复任务")
    try:
        response = client.with_options(max_retries=0).chat.completions.create(model=settings.openai_model, temperature=0,
                    response_format={"type": "json_object"}, max_tokens=8192,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                    timeout=max(1, min(settings.research_planning_timeout_seconds, 180)))
        if response.choices[0].finish_reason=="length":
            raise ModelGenerationFailure("模型输出达到本次长度上限，方案尚未完整；已保存轮次保留，可缩小课程方案范围后新建任务。")
        if response.choices[0].finish_reason!="stop":
            raise ModelGenerationFailure("模型未正常完成本轮输出；已保存轮次保留，可恢复任务。")
        try:return json.loads(response.choices[0].message.content or "null")
        except json.JSONDecodeError as exc:
            raise ModelGenerationFailure("模型返回的方案不是完整JSON，已保存轮次保留，可恢复任务。") from exc
    except ModelGenerationFailure:
        raise
    except Exception as exc:
        # Provider exceptions can contain URLs, credentials or request content.
        if type(exc).__name__=="APITimeoutError":
            raise ModelGenerationFailure("本轮模型请求超时；资料和已保存轮次保留，可恢复任务。") from exc
        raise ModelGenerationFailure("模型连接未完成；资料和已保存轮次保留，可检查连接后恢复任务。") from exc


def execute(owner, role, run_id):
    token = uuid.uuid4().hex
    with connect() as conn:
        row = conn.execute("UPDATE app_research_planning_runs SET status='running',lease_token=%s,lease_until=NOW()+INTERVAL '5 minutes',updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND status='queued' RETURNING context,iterations", (token, run_id, owner, role)).fetchone()
    if not row:
        return
    def progress(phase, done, total):
        with connect() as conn:
            changed = conn.execute("UPDATE app_research_planning_runs SET phase=%s,progress=%s,lease_until=NOW()+INTERVAL '5 minutes',updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s AND status='running'", (phase, Jsonb({"done": done, "total": total}), run_id, owner, role, token)).rowcount
        if not changed:
            raise ValueError("任务租约已变化，旧进程停止写入")
    def save_round(entry):
        with connect() as conn:
            changed = conn.execute("UPDATE app_research_planning_runs SET iterations=iterations||%s,lease_until=NOW()+INTERVAL '5 minutes',updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s AND status='running'", (Jsonb([entry]), run_id, owner, role, token)).rowcount
        if not changed:
            raise ValueError("任务租约已变化，旧进程停止写入")
    def replace_round(entry):
        with connect() as conn:
            changed=conn.execute("UPDATE app_research_planning_runs SET iterations=jsonb_set(iterations,%s,%s,false),lease_until=NOW()+INTERVAL '5 minutes',updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s AND status='running' AND jsonb_array_length(iterations)>%s",([str(entry["iteration"]-1)],Jsonb(entry),run_id,owner,role,token,entry["iteration"]-1)).rowcount
        if not changed:raise ValueError("任务租约或已保存候选发生变化，停止更新内容复核")
    try:
        if row[0].get("model_id") != get_settings().openai_model:
            raise ValueError("模型配置已变化，请保留原任务并创建新任务，不能混用轮次")
        result = planning.run(row[0], generate, progress, get_settings().openai_model, save_round, row[1],audit=audit_candidate,replace_round=replace_round)
        result["report_markdown"] = planning.report(row[0], result)
        with connect() as conn:
            conn.execute("UPDATE app_research_planning_runs SET status=%s,phase='finished',progress=%s,result=%s,error=NULL,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s AND status='running'", (result["status"], Jsonb({"done": len(result["iterations"]), "total": row[0]["request"]["max_iterations"]}), Jsonb(result), run_id, owner, role, token))
    except Exception as exc:
        with connect() as conn:
            message=str(exc) if isinstance(exc,ModelGenerationFailure) else "方案生成未完成；原资料和已保存检查轮次保留，可检查连接后恢复。"
            conn.execute("UPDATE app_research_planning_runs SET status='failed',error=%s,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s AND status='running'", (message, run_id, owner, role, token))


def export(owner, role, run_id):
    with connect() as conn:
        ensure(conn)
        row = conn.execute("SELECT context,result FROM app_research_planning_runs WHERE id=%s AND owner_id=%s AND role=%s", (run_id, owner, role)).fetchone()
    if not row or not row[1]:
        raise ValueError("当前账号没有可导出的方案结果")
    context, result = row
    text = result.get("report_markdown")
    if text is None:
        text = planning.report(context, result) if context.get("reviewer_version") == planning.REVIEWER_VERSION else "# 历史方案任务\n\n检查器已更新。原始输入、候选及检查结果完整保存在input.json与result.json；不使用新契约重写旧报告。\n"
    files = {"input.json": catalog.encode(context), "result.json": catalog.encode(result), "report.md": text.encode("utf-8"),
             "report.html": ("<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>培养调整分析</title><style>body{max-width:1000px;margin:32px auto;font:16px/1.8 sans-serif;padding:0 24px}pre{white-space:pre-wrap;overflow-wrap:anywhere}@media print{body{margin:0;font-size:11pt}}</style><body><pre>" + html.escape(text) + "</pre></body></html>").encode("utf-8"),
             "verify.py": (Path(planning.__file__).with_name("planning_replay.py")).read_bytes(),
             "route_math.py": (Path(planning.__file__).with_name("case_comparison.py")).read_bytes(),
             "README.md": "# 平台方案任务\n\n报告由本任务保存结果生成；含每轮模型候选和程序检查。运行`python -S verify.py`重查输入、结果指纹和选中方案学时；不调用模型，不声称重现模型随机生成或完成语义、先修、资源、改革效果验证。HTML可浏览器打印PDF。该包不是最终四项参赛材料全部完成的回执。\n".encode("utf-8")}
    files["manifest.json"] = catalog.encode({k: hashlib.sha256(v).hexdigest() for k, v in files.items()})
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, content in files.items():
            z.writestr(name, content)
    return out.getvalue()
