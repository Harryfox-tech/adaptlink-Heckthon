"""Durable, owner-scoped decision jobs. No mock results or provider fallbacks."""
from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from app.analysis.contracts import AnalysisConfig
from app.analysis.data import digest, inspect_inputs
from app.analysis.engine import run
from app.core.config import get_settings
from app.core.db import get_psycopg_conninfo
from app.services import adaptation_service as workspace

DDL = (Path(__file__).resolve().parents[2] / "migrations" / "006_adaptation_decision_runs.sql").read_text(encoding="utf-8")
POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="adaptation")
SLOTS = threading.BoundedSemaphore(8)


def connect():
    dsn = get_psycopg_conninfo()
    if not dsn: raise workspace.WorkspaceStorageError("分析存储尚未配置；不会在内存中假装保存任务。")
    try: return psycopg.connect(dsn, connect_timeout=5)
    except psycopg.Error as exc: raise workspace.WorkspaceStorageError("分析存储连接失败，请保留资料后重试。") from exc


def inputs(conn, owner: str, role: str, lock=False):
    conn.execute(workspace.CREATE_SQL)
    row = conn.execute("SELECT revision, payload FROM app_adaptation_workspaces WHERE owner_id=%s AND role=%s" + (" FOR UPDATE" if lock else ""), (owner,role)).fetchone()
    payload = row[1] if row else workspace._blank_payload()
    signature = workspace.scope_signature(payload.get("scope",{}))
    snapshot = {"scope": payload.get("scope",{}), "constraints": payload.get("constraints",{}), "scope_signature": signature,
                "datasets": [d for d in payload.get("datasets",[]) if d.get("scope_signature")==signature]}
    config = payload.get("decision_configuration") if payload.get("decision_scope_signature")==signature else None
    return snapshot, config, row[0] if row else 0


def fingerprint(snapshot, config): return digest({"snapshot":snapshot,"configuration":config})


def preflight(snapshot, configuration):
    config = AnalysisConfig.model_validate(configuration) if configuration else None
    check = inspect_inputs(snapshot,config)
    constraints=snapshot.get("constraints",{})
    if config:
        for field, value in (("credit_limit",config.credit_maximum),("enrollment_change_limit",config.intake_change_percent)):
            if constraints.get(field) is not None and abs(float(constraints[field])-value)>1e-6:
                check["blockers"].append({"key":"constraints."+field,"detail":"分析参数与工作区已保存的 "+field+" 不一致，请统一口径。"})
        if config.evidence_mode=="model":
            settings=get_settings()
            if settings.ai_provider!="openai" or not settings.openai_api_key:
                check["blockers"].append({"key":"model_connection","detail":"模型证据模式尚无可用模型连接；可以提供审核标注，不能自动退回模拟结果。"})
    check["ready"]=not check["blockers"]
    return check


def save_configuration(owner,role,revision,configuration):
    config=AnalysisConfig.model_validate(configuration)
    def change(payload):
        payload["decision_configuration"]=config.model_dump(mode="json")
        payload["decision_scope_signature"]=workspace.scope_signature(payload.get("scope",{}))
        return "保存分析口径", "已保存技能词表、方向规模、课程资源边界与三情景参数；尚未运行分析。"
    workspace._mutate(owner,role,revision,change)
    return state(owner,role)


def present(row, current_digest=None):
    if not row: return None
    # id,digest,status,phase,progress,result,error,lease_until,created,updated
    status=row[2]
    if status=="running" and (row[7] is None or row[7]<datetime.now(timezone.utc)): status="interrupted"
    result=row[5]
    return {"id":row[0],"input_digest":row[1],"status":status,"phase":row[3],"progress":row[4],"result":result,"error":row[6],
            "stale": current_digest is not None and current_digest!=row[1],"created_at":row[8].isoformat(),"updated_at":row[9].isoformat()}


SELECT_RUN="SELECT id,input_digest,status,phase,progress,result,error,lease_until,created_at,updated_at FROM app_adaptation_runs"


def state(owner,role):
    try:
        with connect() as conn:
            conn.execute(DDL)
            snapshot,config,revision=inputs(conn,owner,role)
            row=conn.execute(SELECT_RUN+" WHERE owner_id=%s AND role=%s ORDER BY created_at DESC LIMIT 1",(owner,role)).fetchone()
        return {"storage_available":True,"revision":revision,"configuration":config,"preflight":preflight(snapshot,config),"latest":present(row,fingerprint(snapshot,config))}
    except workspace.WorkspaceStorageError as exc:
        return {"storage_available":False,"revision":0,"configuration":None,"preflight":{"ready":False,"blockers":[{"key":"storage","detail":str(exc)}],"warnings":[],"counts":{},"duplicate_count":0},"latest":None}
    except psycopg.Error as exc: raise workspace.WorkspaceStorageError("分析记录读取失败；未用空白结果覆盖原记录。") from exc


def start(owner,role,revision,request_key):
    with connect() as conn:
        conn.execute(DDL)
        snapshot,config,current_revision=inputs(conn,owner,role,lock=True)
        signature=fingerprint(snapshot,config)
        previous=conn.execute(SELECT_RUN+" WHERE owner_id=%s AND role=%s AND request_key=%s",(owner,role,request_key)).fetchone()
        if previous:
            if previous[1]!=signature: raise workspace.WorkspaceConflict("该请求编号已用于另一份输入，请重新读取后创建新请求。")
            return present(previous,signature),False
        if current_revision!=revision: raise workspace.WorkspaceConflict("工作区已更新，请重新读取后再运行。")
        check=preflight(snapshot,config)
        if not check["ready"]: raise ValueError("；".join(b["detail"] for b in check["blockers"]))
        active=conn.execute("SELECT id FROM app_adaptation_runs WHERE owner_id=%s AND role=%s AND (status='queued' OR (status='running' AND lease_until>NOW())) LIMIT 1",(owner,role)).fetchone()
        if active: raise workspace.WorkspaceConflict("当前账号已有分析任务，请查看进度，避免重复运行。")
        run_id=uuid.uuid4().hex
        conn.execute("INSERT INTO app_adaptation_runs(id,owner_id,role,request_key,input_digest,snapshot,configuration,status) VALUES (%s,%s,%s,%s,%s,%s,%s,'queued')",(run_id,owner,role,request_key,signature,Jsonb(snapshot),Jsonb(config)))
        row=conn.execute(SELECT_RUN+" WHERE id=%s AND owner_id=%s AND role=%s",(run_id,owner,role)).fetchone()
    return present(row,signature),True


def resume(owner,role,run_id):
    with connect() as conn:
        conn.execute(DDL)
        snapshot,config,_=inputs(conn,owner,role,lock=True)
        row=conn.execute(SELECT_RUN+" WHERE id=%s AND owner_id=%s AND role=%s FOR UPDATE",(run_id,owner,role)).fetchone()
        if not row: raise ValueError("未找到当前账号的分析任务")
        item=present(row,fingerprint(snapshot,config))
        if item["stale"]: raise workspace.WorkspaceConflict("原任务的输入已经变化，请使用当前资料重新运行。")
        if item["status"] not in ("queued","failed","interrupted"): raise workspace.WorkspaceConflict("任务正在运行或已经完成，无需恢复。")
        active=conn.execute("SELECT id FROM app_adaptation_runs WHERE owner_id=%s AND role=%s AND id<>%s AND (status='queued' OR (status='running' AND lease_until>NOW())) LIMIT 1",(owner,role,run_id)).fetchone()
        if active: raise workspace.WorkspaceConflict("当前已有其他分析任务，请先查看其进度。")
        conn.execute("UPDATE app_adaptation_runs SET status='queued',error=NULL,lease_token=NULL,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s",(run_id,owner,role))


def enqueue(owner,role,run_id):
    if not SLOTS.acquire(blocking=False): return False
    def task():
        try: execute(owner,role,run_id)
        finally: SLOTS.release()
    POOL.submit(task)
    return True


def execute(owner,role,run_id):
    token=uuid.uuid4().hex
    with connect() as conn:
        row=conn.execute("UPDATE app_adaptation_runs SET status='running',lease_token=%s,lease_until=NOW()+INTERVAL '5 minutes',updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND status='queued' RETURNING snapshot,configuration",(token,run_id,owner,role)).fetchone()
    if not row: return
    def progress(phase,done,total):
        with connect() as conn:
            changed=conn.execute("UPDATE app_adaptation_runs SET phase=%s,progress=%s,lease_until=NOW()+INTERVAL '5 minutes',updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s AND status='running'",(phase,Jsonb({"done":done,"total":total}),run_id,owner,role,token)).rowcount
        if not changed: raise ValueError("任务租约已变化，旧进程停止写入")
    def cached(key):
        with connect() as conn:
            found=conn.execute("SELECT value FROM app_adaptation_evidence WHERE owner_id=%s AND role=%s AND cache_key=%s",(owner,role,key)).fetchone()
        return found[0] if found else None
    def save(key,value):
        with connect() as conn:
            conn.execute("INSERT INTO app_adaptation_evidence(owner_id,role,cache_key,value) VALUES (%s,%s,%s,%s) ON CONFLICT(owner_id,role,cache_key) DO UPDATE SET value=EXCLUDED.value,updated_at=NOW()",(owner,role,key,Jsonb(value)))
    def generate(system,user):
        from app.services.agent_llm_service import llm_generate_json
        value,error=llm_generate_json(system,user,temperature=0)
        if error or value is None: raise ValueError("模型证据服务未完成请求；已保存原资料与通过校验的片段，可检查连接后恢复。")
        return value
    try:
        result=run(row[0],row[1],generate=generate,cached=cached,save=save,progress=progress,model_id=get_settings().openai_model)
        with connect() as conn:
            conn.execute("UPDATE app_adaptation_runs SET status=%s,phase='finished',progress=%s,result=%s,error=NULL,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s",(result["status"],Jsonb({"done":1,"total":1}),Jsonb(result),run_id,owner,role,token))
    except Exception as exc:
        # Never persist provider exceptions, connection strings, keys, or raw stack traces.
        message=str(exc)[:2000] if isinstance(exc,ValueError) else "计算未完成；输入快照和已校验证据已保存，可检查服务后恢复。"
        with connect() as conn:
            conn.execute("UPDATE app_adaptation_runs SET status='failed',error=%s,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s",(message,run_id,owner,role,token))


def export_inputs(owner,role,run_id):
    with connect() as conn:
        conn.execute(DDL)
        row=conn.execute("SELECT snapshot,configuration,result FROM app_adaptation_runs WHERE id=%s AND owner_id=%s AND role=%s",(run_id,owner,role)).fetchone()
    if not row or not row[2]: raise ValueError("当前账号没有可导出的已完成结果")
    return row
