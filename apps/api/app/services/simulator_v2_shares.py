"""Explicit, revocable access to a fixed report summary; no raw source sharing."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from app.services import auth_service
from app.services.simulator_v2_repository import StoreError, repository


def resolve_recipient(kind, identifier):
    """Exact lookup, no directory of private school accounts."""
    identifier = identifier.strip()
    conninfo = auth_service._conninfo()
    if not conninfo:
        with auth_service._mem_lock:
            if kind == "enterprise":
                name = auth_service._mem_companies.get(identifier)
                result = (identifier, name) if name else None
            else:
                account = auth_service._mem_accounts["school"].get(identifier.lower())
                result = (account["id"], account["display_name"]) if account else None
    else:
        try:
            with psycopg.connect(conninfo, connect_timeout=5) as conn:
                if kind == "enterprise":
                    result = conn.execute("SELECT company_id,name FROM app_enterprise_companies WHERE company_id=%s", (identifier,)).fetchone()
                else:
                    result = conn.execute("SELECT id,display_name FROM app_auth_school WHERE email=%s", (identifier.lower(),)).fetchone()
        except psycopg.Error:
            raise StoreError(503,"暂时无法核对接收方，请稍后重试") from None
    if not result:
        raise StoreError(404,"未找到指定接收方，请核对企业编号或高校账号邮箱")
    return {"kind":kind, "id":result[0], "name":result[1]}


class ShareRepository:
    def __init__(self, sessions=repository):
        self.sessions = sessions

    @staticmethod
    def summary(session):
        report = session["snapshot"].get("report")
        if not report or report.get("review_required") or session["status"] not in {"completed", "inconclusive"}:
            raise StoreError(409,"请先完成训练或处理待复核依据，再预览分享")
        return {"report_id":report["id"], "version":report["version"], "title":session["snapshot"]["title"],
                "created_at":report["created_at"], "rubric_version":report["rubric_version"],
                "criteria":[{k:c[k] for k in ("label", "independent_level", "assisted_level", "status")} for c in report["criteria"]],
                "next_steps":report["next_steps"], "limits":report["limits"]}

    def view(self, conn, row):
        source = self.sessions.owned(conn, row["session_id"], row["owner_student_id"])
        current = source["snapshot"].get("report")
        state = row["status"]
        if state != "revoked":
            if row["expires_at"] <= datetime.now(timezone.utc): state = "expired"
            elif not current or current["id"] != row["report_id"] or current.get("review_required") or source["status"] not in {"completed", "inconclusive"}: state = "stale"
        return {"id":row["id"], "session_id":row["session_id"], "report_id":row["report_id"],
                "recipient_kind":row["recipient_kind"], "recipient_id":row["recipient_id"], "recipient_name":row["recipient_name"],
                "status":state, "expires_at":row["expires_at"].isoformat(),
                "summary":row["snapshot"] if state in {"active", "preview"} else None}

    def preview(self, sid, owner, version, recipient, days, student_name="学生"):
        with self.sessions.connection() as conn:
            source = self.sessions.owned(conn, sid, owner, True)
            if source["state_version"] != version: raise StoreError(409,"报告已更新，请刷新后预览")
            summary = self.summary(source)
            summary["student_name"] = student_name
            row = conn.execute("""INSERT INTO sim_v2_shares(id,session_id,owner_student_id,report_id,recipient_kind,recipient_id,recipient_name,snapshot,expires_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
                (uuid4().hex,sid,owner,summary["report_id"],recipient["kind"],recipient["id"],recipient["name"],Jsonb(summary),datetime.now(timezone.utc)+timedelta(days=days))).fetchone()
            self.sessions.event(conn,sid,version,"share_previewed",{"share_id":row["id"],"recipient_kind":recipient["kind"],"recipient_id":recipient["id"]})
            return self.view(conn,row)

    def change(self, share_id, owner, operation):
        with self.sessions.connection() as conn:
            row = conn.execute("SELECT * FROM sim_v2_shares WHERE id=%s AND owner_student_id=%s FOR UPDATE",(share_id,owner)).fetchone()
            if not row: raise StoreError(404,"分享不存在")
            source = self.sessions.owned(conn,row["session_id"],owner,True)
            current = self.view(conn,row)
            desired = "active" if operation == "confirm" else "revoked"
            if row["status"] == desired: return current
            if operation == "confirm" and current["status"] != "preview": raise StoreError(409,"预览已失效，请重新预览")
            field = "confirmed_at" if operation == "confirm" else "revoked_at"
            row = conn.execute(f"UPDATE sim_v2_shares SET status=%s,{field}=NOW() WHERE id=%s RETURNING *",(desired,share_id)).fetchone()
            self.sessions.event(conn,row["session_id"],source["state_version"],"share_"+operation,{"share_id":share_id})
            return self.view(conn,row)

    def owned(self, owner, sid=None):
        with self.sessions.connection() as conn:
            rows=conn.execute("SELECT * FROM sim_v2_shares WHERE owner_student_id=%s AND (%s::text IS NULL OR session_id=%s) ORDER BY created_at DESC LIMIT 100",(owner,sid,sid)).fetchall()
            return [self.view(conn,r) for r in rows]

    def received(self, kind, recipient, actor, share_id=None):
        with self.sessions.connection() as conn:
            rows=conn.execute("SELECT * FROM sim_v2_shares WHERE recipient_kind=%s AND recipient_id=%s AND status!='preview' AND (%s::text IS NULL OR id=%s) ORDER BY created_at DESC LIMIT 100",(kind,recipient,share_id,share_id)).fetchall()
            if share_id and not rows: raise StoreError(404,"分享不存在")
            results=[]
            for row in rows:
                item=self.view(conn,row)
                if item["status"] == "revoked":
                    if share_id: raise StoreError(404,"分享不存在")
                    continue
                results.append(item)
                source=self.sessions.owned(conn,row["session_id"],row["owner_student_id"])
                self.sessions.event(conn,row["session_id"],source["state_version"],"share_read",{"share_id":row["id"],"actor_id":actor})
            return results

    def validate_application(self, share_id, owner, company_id):
        matches=[s for s in self.owned(owner) if s["id"] == share_id]
        if not matches or matches[0]["status"] != "active" or matches[0]["recipient_kind"] != "enterprise" or matches[0]["recipient_id"] != company_id:
            raise StoreError(409,"报告分享与本次企业不匹配或已失效，请重新预览授权")
        return share_id


shares = ShareRepository()
