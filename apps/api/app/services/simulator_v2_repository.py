"""PostgreSQL is authoritative. No memory fallback for v2 sessions."""
import hashlib
import json
from contextlib import contextmanager
from uuid import uuid4
from threading import Lock

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool, PoolTimeout

from app.core.db import get_psycopg_conninfo


class StoreError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message
        super().__init__(message)


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class SessionRepository:
    def __init__(self, conninfo=None, schema=None):
        self.conninfo = conninfo
        self.schema = schema
        self._pool = None
        self._pool_lock = Lock()

    def close(self):
        if self._pool is not None:
            self._pool.close()
            self._pool = None

    @contextmanager
    def connection(self):
        conninfo = self.conninfo or get_psycopg_conninfo()
        if not conninfo:
            raise StoreError(503, "数据库未配置，训练尚未保存")
        try:
            with self._pool_lock:
                if self._pool is None:
                    self._pool = ConnectionPool(conninfo, min_size=0, max_size=4, timeout=10, open=True,
                                                kwargs={"connect_timeout":5,"row_factory":dict_row})
            with self._pool.connection() as conn:
                if self.schema:
                    conn.execute(psycopg.sql.SQL("SET LOCAL search_path TO {}").format(psycopg.sql.Identifier(self.schema)))
                yield conn
        except (psycopg.Error, PoolTimeout):
            raise StoreError(503, "训练存储暂不可用，请稍后恢复；系统没有切换到临时保存") from None

    def ready(self):
        from app.services.simulator_v2_migrations import ready
        with self.connection() as conn:
            return ready(conn)

    @staticmethod
    def event(conn, sid, version, kind, data, run_id=None):
        conn.execute(
            "INSERT INTO sim_v2_events(event_id,session_id,run_id,event_type,state_version,data) VALUES (%s,%s,%s,%s,%s,%s)",
            (uuid4().hex,sid,run_id,kind,version,Jsonb(data)),
        )

    @staticmethod
    def owned(conn, sid, owner, lock=False):
        row = conn.execute(
            "SELECT * FROM sim_v2_sessions WHERE id=%s AND owner_student_id=%s"+(" FOR UPDATE" if lock else ""),
            (sid,owner),
        ).fetchone()
        if row is None:
            raise StoreError(404, "训练不存在")
        return row

    @staticmethod
    def reference_snapshot(snapshot):
        """Discard historical copied text, including snapshots from early v2."""
        result = dict(snapshot)
        legacy = result.pop("prior_context", None)
        result.pop("_prior_context_revision", None)
        if not result.get("prior_context_ref") and isinstance(legacy, dict) and legacy.get("session_id"):
            result["prior_context_ref"] = {"session_id": legacy["session_id"]}
        return result

    def resolve_prior(self, conn, row, snapshot):
        from app.services.simulator_v2_context import learning_context
        ref = self.reference_snapshot(snapshot).get("prior_context_ref")
        if not ref or ref.get("session_id") == row["id"]:
            return None, None
        source = conn.execute(
            "SELECT * FROM sim_v2_sessions WHERE id=%s AND owner_student_id=%s FOR SHARE",
            (ref.get("session_id"), row["owner_student_id"]),
        ).fetchone()
        if not source:
            return None, None
        reports = learning_context([self.view(source)])["reports"]
        return (reports[0] if reports else None), source["state_version"]

    @staticmethod
    def view(row):
        return {**SessionRepository.reference_snapshot(row["snapshot"]), "session_id":row["id"], "state_version":row["state_version"],
                "status":row["status"], "active_run_id":row["active_run_id"], "persisted":True}

    def create(self, owner, request, snapshot):
        snapshot = self.reference_snapshot(snapshot)
        sid = uuid4().hex
        value = request.model_dump()
        if value.get("practice_job_id") is None: value.pop("practice_job_id", None)
        if value.get("custom_training") is None: value.pop("custom_training", None)
        with self.connection() as conn:
            row = conn.execute(
                """INSERT INTO sim_v2_sessions(id,owner_student_id,create_key,create_hash,state_version,status,snapshot)
                   VALUES (%s,%s,%s,%s,1,'awaiting_student',%s)
                   ON CONFLICT(owner_student_id,create_key) DO NOTHING RETURNING *""",
                (sid,owner,request.idempotency_key,digest(value),Jsonb(snapshot)),
            ).fetchone()
            if row is None:
                row = conn.execute("SELECT * FROM sim_v2_sessions WHERE owner_student_id=%s AND create_key=%s",
                                   (owner,request.idempotency_key)).fetchone()
                if row["create_hash"] != digest(value):
                    raise StoreError(409,"相同请求标识不能用于不同任务")
            else:
                self.event(conn,sid,1,"task_ready",snapshot)
            return self.view(row)

    def get(self, sid, owner):
        with self.connection() as conn:
            result=self.view(self.owned(conn,sid,owner))
            if result["status"] in {"processing","failed_retryable"}:
                run=conn.execute("SELECT request FROM sim_v2_runs WHERE session_id=%s ORDER BY input_version DESC LIMIT 1",(sid,)).fetchone()
                if run:
                    result["saved_submission"]=run["request"]["action"]
            return result

    def growth_rows(self, owner):
        # Bound the replay and keep user files, dialogue and report histories out of it.
        with self.connection() as conn:
            return conn.execute("""
                SELECT id AS session_id, status, snapshot->>'scenario_id' AS scenario_id,
                    snapshot->>'protocol_version' AS protocol_version,
                    snapshot->>'practice_job_id' AS practice_job_id,
                    snapshot->>'task_id' AS task_id, snapshot->>'material' AS material,
                    snapshot#>>'{materials,0,text}' AS initial_material,
                    snapshot#>>'{custom_training,difficulty}' AS difficulty,
                    snapshot#>>'{report_versions,0,report,created_at}' AS first_time,
                    snapshot->'report' AS report, snapshot->'observations' AS observations
                FROM sim_v2_sessions
                WHERE owner_student_id=%s AND status IN ('completed','inconclusive')
                ORDER BY updated_at DESC, id DESC LIMIT 200
            """, (owner,)).fetchall()

    def list_sessions(self, owner):
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM sim_v2_sessions WHERE owner_student_id=%s ORDER BY updated_at DESC LIMIT 30",(owner,)).fetchall()
            return [self.view(row) for row in rows]

    def accept(self, sid, owner, request):
        value = request.model_dump()
        with self.connection() as conn:
            row = self.owned(conn,sid,owner,True)
            previous = conn.execute("SELECT * FROM sim_v2_runs WHERE session_id=%s AND idempotency_key=%s",
                                    (sid,request.idempotency_key)).fetchone()
            if previous:
                if previous["request_hash"] != digest(value):
                    raise StoreError(409,"相同请求标识对应不同内容")
                return previous["id"], False
            if row["state_version"] != request.expected_version:
                raise StoreError(409,"页面版本已更新，请刷新后重新提交")
            reviewing = request.action.type == "request_review"
            allowed = {"completed", "inconclusive", "failed_retryable"} if reviewing else {"awaiting_student", "failed_retryable"}
            if row["status"] not in allowed or row["active_run_id"]:
                raise StoreError(409,"当前训练不能提交，请等待正在处理的动作或恢复页面")
            if reviewing:
                if not row["snapshot"].get("report") or not any(o["id"] == request.action.observation_id for o in row["snapshot"]["observations"]+row["snapshot"]["claims"]):
                    raise StoreError(422,"请选择本报告中的观察进行复核")
                if len(row["snapshot"].get("reviews", [])) >= 6:
                    raise StoreError(429,"本次报告已达到复核次数上限，请通过新任务补充依据")
            elif row["snapshot"].get("report"):
                raise StoreError(409,"报告已生成，请继续复核或开始新训练")
            if row["snapshot"]["task_id"] != request.task_id:
                raise StoreError(409,"任务已改变，请刷新后再回答")
            if request.action.type == "submit_plan" and row["snapshot"]["scenario_id"] != "academic-team-plan":
                raise StoreError(422,"当前情境不接受学业计划")
            run_count = conn.execute("SELECT COUNT(*) AS n FROM sim_v2_runs WHERE session_id=%s", (sid,)).fetchone()["n"]
            if run_count >= 24 and request.action.type not in {"finish", "skip"}:
                raise StoreError(429,"本次训练已达到处理次数上限，请结束并查看已有观察")
            run_id = uuid4().hex
            version = row["state_version"]+1
            conn.execute("""INSERT INTO sim_v2_runs(id,session_id,idempotency_key,request_hash,input_version,status,request)
                            VALUES (%s,%s,%s,%s,%s,'accepted',%s)""",
                         (run_id,sid,request.idempotency_key,digest(value),version,Jsonb(value)))
            conn.execute("UPDATE sim_v2_sessions SET state_version=%s,status='processing',active_run_id=%s,updated_at=NOW() WHERE id=%s",
                         (version,run_id,sid))
            self.event(conn,sid,version,"accepted",{"action":value["action"],"task_id":request.task_id},run_id)
            return run_id, True

    def begin(self, sid, run_id):
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM sim_v2_sessions WHERE id=%s FOR UPDATE",(sid,)).fetchone()
            if not row or row["active_run_id"] != run_id:
                return None
            run = conn.execute("UPDATE sim_v2_runs SET status='running' WHERE id=%s AND status='accepted' RETURNING *",(run_id,)).fetchone()
            if not run:
                return None
            self.event(conn,sid,row["state_version"],"activity",{"message":"正在检查任务表现与证据依据"},run_id)
            snapshot = self.reference_snapshot(row["snapshot"])
            prior, revision = self.resolve_prior(conn, row, snapshot)
            snapshot["prior_context"] = prior
            snapshot["_prior_context_revision"] = revision
            return snapshot,run["request"]

    def complete(self, sid, run_id, snapshot, status):
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM sim_v2_sessions WHERE id=%s FOR UPDATE",(sid,)).fetchone()
            if not row or row["active_run_id"] != run_id:
                return False
            _, revision = self.resolve_prior(conn, row, snapshot)
            if snapshot.get("_prior_context_revision") != revision:
                raise StoreError(409, "接续依据已更新，本次输出未采用；请重试")
            snapshot = self.reference_snapshot(snapshot)
            version = row["state_version"]+1
            conn.execute("UPDATE sim_v2_sessions SET snapshot=%s,state_version=%s,status=%s,active_run_id=NULL,updated_at=NOW() WHERE id=%s",
                         (Jsonb(snapshot),version,status,sid))
            conn.execute("UPDATE sim_v2_runs SET status='completed',finished_at=NOW() WHERE id=%s",(run_id,))
            self.event(conn,sid,version,"report_ready" if status in {"completed","inconclusive"} else "task_ready",snapshot,run_id)
            return True

    def fail(self, sid, run_id, error_code="evaluation_unavailable"):
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM sim_v2_sessions WHERE id=%s FOR UPDATE",(sid,)).fetchone()
            if not row or row["active_run_id"] != run_id:
                return
            version = row["state_version"]+1
            conn.execute("UPDATE sim_v2_sessions SET state_version=%s,status='failed_retryable',active_run_id=NULL,updated_at=NOW() WHERE id=%s",(version,sid))
            conn.execute("UPDATE sim_v2_runs SET status='failed',error_code=%s,finished_at=NOW() WHERE id=%s",(error_code,run_id))
            self.event(conn,sid,version,"run_failed",{"code":error_code,"message":"本次评估未完成，原始提交已保存；可以重试或结束，不会生成替代分数"},run_id)

    def cancel(self, sid, owner, expected_version):
        with self.connection() as conn:
            row = self.owned(conn,sid,owner,True)
            if row["state_version"] != expected_version:
                raise StoreError(409,"页面版本已更新")
            if row["status"] in {"completed","inconclusive","cancelled"}:
                return self.view(row)
            if row["active_run_id"]:
                conn.execute("UPDATE sim_v2_runs SET status='cancelled',finished_at=NOW() WHERE id=%s",(row["active_run_id"],))
            version = row["state_version"]+1
            updated = conn.execute("UPDATE sim_v2_sessions SET state_version=%s,status='cancelled',active_run_id=NULL,updated_at=NOW() WHERE id=%s RETURNING *",(version,sid)).fetchone()
            self.event(conn,sid,version,"run_cancelled",{},row["active_run_id"])
            return self.view(updated)

    def recover(self, sid, owner, expected_version):
        # A crashed worker may have sent a model request. Never automatically
        # resubmit that request: release only expired work and disclose unknown.
        with self.connection() as conn:
            row = self.owned(conn,sid,owner,True)
            if row["state_version"] != expected_version:
                raise StoreError(409,"页面版本已更新")
            if row["status"] != "processing":
                return self.view(row)
            run = conn.execute("SELECT * FROM sim_v2_runs WHERE id=%s AND created_at < NOW()-INTERVAL '5 minutes'",(row["active_run_id"],)).fetchone()
            if not run:
                raise StoreError(409,"动作仍在处理中，请等待；超过五分钟后可恢复")
            version = row["state_version"]+1
            conn.execute("UPDATE sim_v2_runs SET status='unknown',error_code='worker_expired',finished_at=NOW() WHERE id=%s",(run["id"],))
            updated = conn.execute("UPDATE sim_v2_sessions SET state_version=%s,status='failed_retryable',active_run_id=NULL,updated_at=NOW() WHERE id=%s RETURNING *",(version,sid)).fetchone()
            self.event(conn,sid,version,"run_failed",{"code":"worker_expired","message":"执行中断，外部调用状态未知；未自动重发，请确认后重试"},run["id"])
            return self.view(updated)

    def events(self, sid, owner, after=0):
        with self.connection() as conn:
            self.owned(conn,sid,owner)
            return conn.execute("SELECT sequence,event_id,session_id,run_id,event_type,state_version,data FROM sim_v2_events WHERE session_id=%s AND sequence>%s ORDER BY sequence LIMIT 100",(sid,after)).fetchall()

    def attach_artifact(self, sid, owner, version, extracted, content):
        with self.connection() as conn:
            row = self.owned(conn,sid,owner,True)
            content_hash = hashlib.sha256(content).hexdigest()
            duplicate = conn.execute("SELECT id,status FROM sim_v2_artifacts WHERE session_id=%s AND content_hash=%s",(sid,content_hash)).fetchone()
            if duplicate:
                if duplicate["status"] != "active":
                    raise StoreError(409,"该文件已撤回；需要重新提供修订后的材料")
                return self.view(row)
            if row["state_version"] != version or row["status"] not in {"awaiting_student","failed_retryable"}:
                raise StoreError(409,"当前不能添加材料，请等待动作结束并刷新")
            snapshot = row["snapshot"]
            artifacts = snapshot.setdefault("artifacts",[])
            if len(artifacts)>=5:
                raise StoreError(422,"每次训练最多5份材料，请优先选择直接相关的证据")
            if sum(len(s["text"]) for s in snapshot["materials"]+extracted["segments"])>50000:
                raise StoreError(422,"本次材料总量超过50000字，请精简")
            conn.execute("INSERT INTO sim_v2_artifacts(id,session_id,owner_student_id,filename,content_hash,content,extracted) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                         (extracted["id"],sid,owner,extracted["filename"],content_hash,content,Jsonb(extracted)))
            artifacts.append({"id":extracted["id"],"filename":extracted["filename"],"status":"active","limits":extracted["limits"]})
            snapshot["materials"].extend(extracted["segments"])
            snapshot["reason_summary"] = "材料已保存。下一次回答时说明你希望它支持哪项声明。"
            updated=conn.execute("UPDATE sim_v2_sessions SET snapshot=%s,state_version=state_version+1,updated_at=NOW() WHERE id=%s RETURNING *",(Jsonb(snapshot),sid)).fetchone()
            self.event(conn,sid,updated["state_version"],"evidence_updated",{"artifact_id":extracted["id"],"filename":extracted["filename"]})
            return self.view(updated)

    def revoke_artifact(self, sid, owner, artifact_id, version):
        with self.connection() as conn:
            row=self.owned(conn,sid,owner,True)
            if row["state_version"]!=version or row["active_run_id"]:
                raise StoreError(409,"当前不能撤回，请等待处理结束并刷新")
            artifact=conn.execute("SELECT * FROM sim_v2_artifacts WHERE id=%s AND session_id=%s AND owner_student_id=%s",(artifact_id,sid,owner)).fetchone()
            if not artifact:
                raise StoreError(404,"材料不存在")
            if artifact["status"]=="revoked":
                return self.view(row)
            snapshot=row["snapshot"]
            ids={s["id"] for s in artifact["extracted"]["segments"]}
            from app.services.simulator_v2_review import archive_report
            archive_report(snapshot)
            snapshot["materials"]=[s for s in snapshot["materials"] if s["id"] not in ids]
            for item in snapshot.get("artifacts",[]):
                if item["id"]==artifact_id:item["status"]="revoked"
            for item in snapshot["observations"]+snapshot["claims"]:
                if any(ref["source_id"] in ids for ref in item["evidence_refs"]):
                    item["review_required"]=True
                    item["support_status"]="stale"
                    # Keep hash/locator for audit, redact withdrawn quote content.
                    for ref in item["evidence_refs"]:
                        if ref["source_id"] in ids: ref["quote"]="[材料已撤回]"
            if snapshot.get("report"):
                from app.services.simulator_v2_engine import report
                original=snapshot["report"]
                row["status"]=report(snapshot,"材料已撤回，依赖该材料的判断需要复核")
                snapshot["report"]["supersedes_id"]=original["id"]
                snapshot["report"]["version"]=original["version"]+1
                snapshot["report"]["review_required"]=True
            # Version history is retained for audit, but withdrawn quote text
            # must not reappear through a previous report or review result.
            def redact(value):
                if isinstance(value, dict):
                    refs = value.get("evidence_refs", [])
                    if any(ref.get("source_id") in ids for ref in refs):
                        value["review_required"] = True
                        for ref in refs:
                            if ref.get("source_id") in ids:
                                ref["quote"] = "[材料已撤回]"
                    for child in value.values():
                        redact(child)
                elif isinstance(value, list):
                    for child in value:
                        redact(child)
            redact(snapshot.get("report_versions", []))
            redact(snapshot.get("reviews", []))
            # Retain the source IDs, not source text, in the withdrawn artifact.
            conn.execute("UPDATE sim_v2_artifacts SET status='revoked',content=NULL,extracted=%s WHERE id=%s",(Jsonb({"revoked":True,"source_ids":sorted(ids)}),artifact_id))
            updated=conn.execute("UPDATE sim_v2_sessions SET snapshot=%s,status=%s,state_version=state_version+1,updated_at=NOW() WHERE id=%s RETURNING *",(Jsonb(snapshot),row["status"],sid)).fetchone()
            self.event(conn,sid,updated["state_version"],"evidence_updated",{"artifact_id":artifact_id,"status":"revoked"})
            return self.view(updated)


repository = SessionRepository()
