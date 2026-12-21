import json
from typing import Literal
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import Field

from app.api.deps.student_auth import require_student
from app.core.config import get_settings
from app.schemas.auth import AuthUser
from app.schemas.simulator_v2 import SessionCreate, ActionRequest, StrictModel
from app.services.simulator_v2_engine import initial_snapshot, advance, EvaluationError
from app.services.simulator_v2_repository import repository, StoreError
from app.services.simulator_v2_artifacts import extract_artifact, MAX_BYTES
from app.services.simulator_v2_context import learning_context
from app.services.simulator_v2_shares import shares, resolve_recipient
from app.services import auth_service
from app.api.deps.student_auth import extract_bearer_token

router = APIRouter()


def enabled():
    if not get_settings().simulator_v2_enabled:
        raise HTTPException(503,"新版训练尚未启用，现有模拟入口仍可使用")


class SharePreview(StrictModel):
    expected_version: int = Field(ge=1)
    recipient_kind: Literal["enterprise", "school"]
    recipient_identifier: str = Field(min_length=1, max_length=320)
    valid_days: Literal[7, 30, 90] = 30


class ShareConfirmation(StrictModel):
    confirmed: Literal[True]


@router.post("/sessions/{session_id}/share-preview", dependencies=[Depends(enabled)])
def preview_share(session_id: str, payload: SharePreview, user: AuthUser=Depends(require_student)):
    execute(repository.get,session_id,user.id)
    recipient=execute(resolve_recipient,payload.recipient_kind,payload.recipient_identifier)
    return execute(shares.preview,session_id,user.id,payload.expected_version,recipient,payload.valid_days,user.display_name)


@router.get("/sessions/{session_id}/shares")
def own_shares(session_id: str, user: AuthUser=Depends(require_student)):
    execute(repository.get,session_id,user.id)
    return {"items":execute(shares.owned,user.id,session_id)}


@router.get("/shares")
def all_own_shares(user: AuthUser=Depends(require_student)):
    return {"items":execute(shares.owned,user.id)}


@router.post("/shares/{share_id}/confirm", dependencies=[Depends(enabled)])
def confirm_share(share_id: str, payload: ShareConfirmation, user: AuthUser=Depends(require_student)):
    return execute(shares.change,share_id,user.id,"confirm")


@router.post("/shares/{share_id}/revoke")
def revoke_share(share_id: str, user: AuthUser=Depends(require_student)):
    return execute(shares.change,share_id,user.id,"revoke")


def recipient_context(authorization: str | None=Header(default=None)):
    token=extract_bearer_token(authorization) or ""
    for role in ("enterprise", "school"):
        try: user=auth_service.require_user(token,role=role)
        except ValueError: continue
        recipient=auth_service.get_enterprise_company_id(user.id) if role == "enterprise" else user.id
        if not recipient: raise HTTPException(403,"接收方账号未绑定企业")
        return role,recipient,user.id
    raise HTTPException(401,"请使用获授权的企业或高校账号登录")


@router.get("/received-shares", dependencies=[Depends(enabled)])
def received_shares(ctx=Depends(recipient_context)):
    return {"items":execute(shares.received,*ctx)}


@router.get("/received-shares/{share_id}", dependencies=[Depends(enabled)])
def received_share(share_id: str, ctx=Depends(recipient_context)):
    return execute(shares.received,*ctx,share_id)[0]


def execute(call, *args):
    try:
        return call(*args)
    except StoreError as exc:
        raise HTTPException(exc.status,exc.message) from None


def public_session(result):
    result = dict(result)
    result.pop("usage", None)
    result.pop("decisions", None)
    # Diagnostic answers and evaluator results are disclosed at the end, not
    # leaked through the read API before the student finishes independently.
    if result.get("mode") != "training" and not result.get("report"):
        result["observations"] = []
        result["claims"] = []
        result["checks"] = []
        result.pop("submitted_plan_check", None)
    return result


@router.get("/capabilities")
def capabilities(user: AuthUser=Depends(require_student)):
    from app.services.simulator_v2_custom import catalog
    return {"enabled":get_settings().simulator_v2_enabled,"protocol_version":"v2","file_uploads":True,
            "custom_training":True,"training_catalog":catalog()}


@router.post("/sessions", dependencies=[Depends(enabled)])
def create_session(payload: SessionCreate, user: AuthUser=Depends(require_student),
                   x_adaptlink_account: str | None=Header(default=None)):
    if isinstance(x_adaptlink_account, str) and x_adaptlink_account != user.id:
        raise HTTPException(409, "当前账号已切换，请刷新后再开始练习")
    snapshot=initial_snapshot(payload)
    if payload.practice_job_id:
        from app.services.application_service import get_open_job_for_application
        try:
            job = get_open_job_for_application(payload.practice_job_id)
        except ValueError as exc:
            raise HTTPException(503, "暂时无法核对在招岗位") from exc
        if not job or payload.scenario_id != "custom-challenge":
            raise HTTPException(409, "岗位已下架或训练类型已变化，请重新选择")
        # A personal practice context only, never an endorsement by the employer.
        snapshot["practice_job_id"] = job.job_id
    if payload.source_session_id:
        previous=execute(repository.get,payload.source_session_id,user.id)
        context=learning_context([previous])
        if context["reports"]:
            snapshot["prior_context_ref"]={"session_id":previous["session_id"]}
            snapshot["reason_summary"]="接续上次有依据的训练记录，本次用新的表现验证。"
            if (payload.scenario_id == "academic-team-plan" and previous.get("transfer")
                    and payload.mode == "diagnosis"):
                # Hold hours and dependencies fixed for the schedule validator.
                # Rotate a real planning constraint, not just a new identifier.
                variants = [
                    "其中一名队员可能延迟交付。给出预警时间、备用安排和取舍依据。",
                    "两人对缩减范围有分歧。提出决策规则，写出两种选择的代价。",
                    "团队需远程接力。给出每次交接的验收条件和出现返工时的应对办法。",
                    "导师要求先验证研究假设。说明验证失败会怎样改变后续安排。"]
                index = int(previous.get("planning_variant", -1)) + 1
                snapshot["planning_variant"] = index % len(variants)
                snapshot["material"] += "\n【复测条件】" + variants[snapshot["planning_variant"]]
                snapshot["materials"][0]["text"] = snapshot["material"]
                snapshot["messages"][0]["text"] = snapshot["material"]
            if any(m["text"]==snapshot["material"] for m in previous["materials"]):
                snapshot["assistance"]="partial_example"
                snapshot["reason_summary"]="这道任务曾经练习过，本次作为复习记录，不计为新题独立复测。"
    return public_session(execute(repository.create,user.id,payload,snapshot))


@router.get("/context", dependencies=[Depends(enabled)])
def student_context(user: AuthUser=Depends(require_student)):
    from app.services.growth_model import growth, recommend
    sessions = execute(repository.list_sessions, user.id)
    context = learning_context(sessions)
    rows = execute(repository.growth_rows, user.id) if sessions else []
    context["growth"] = growth(rows)
    tracks = context["growth"]["tracks"]
    if tracks and not context["ongoing"]:
        context["next_task"] = recommend(tracks[0])
    return context


@router.get("/sessions", dependencies=[Depends(enabled)])
def list_sessions(user: AuthUser=Depends(require_student)):
    return {"items":[public_session(s) for s in execute(repository.list_sessions,user.id)]}


@router.get("/sessions/{session_id}", dependencies=[Depends(enabled)])
def get_session(session_id: str,user: AuthUser=Depends(require_student)):
    return public_session(execute(repository.get,session_id,user.id))


def process_action(sid,run_id):
    try:
        work=repository.begin(sid,run_id)
        if work is None:
            return
        snapshot,payload=work
        result,status=advance(snapshot,payload["action"])
        repository.complete(sid,run_id,result,status)
    except EvaluationError as exc:
        try:
            repository.fail(sid,run_id,str(exc))
        except StoreError:
            pass  # Durable accepted event remains recoverable.
    except ValueError:
        try:
            repository.fail(sid,run_id,"invalid_evaluation_output")
        except StoreError:
            pass  # Durable accepted event remains recoverable.
    except Exception:
        try:
            repository.fail(sid,run_id,"execution_interrupted")
        except StoreError:
            pass


@router.post("/sessions/{session_id}/actions",status_code=202,dependencies=[Depends(enabled)])
def action(session_id: str,payload: ActionRequest,background: BackgroundTasks,user: AuthUser=Depends(require_student)):
    run_id,fresh=execute(repository.accept,session_id,user.id,payload)
    if fresh:
        background.add_task(process_action,session_id,run_id)
    return {"run_id":run_id,"session_id":session_id,"accepted":True,"duplicate":not fresh}


class ControlRequest(StrictModel):
    expected_version: int=Field(ge=1)


@router.post("/sessions/{session_id}/artifacts", dependencies=[Depends(enabled)])
def upload_artifact(session_id: str, expected_version: int=Form(..., ge=1), file: UploadFile=File(...), user: AuthUser=Depends(require_student)):
    execute(repository.get,session_id,user.id)
    try:
        content=file.file.read(MAX_BYTES+1)
        extracted=extract_artifact(file.filename or "",content)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None
    finally:
        file.file.close()
    return public_session(execute(repository.attach_artifact,session_id,user.id,expected_version,extracted,content))


@router.post("/sessions/{session_id}/artifacts/{artifact_id}/revoke", dependencies=[Depends(enabled)])
def revoke_artifact(session_id: str, artifact_id: str, payload: ControlRequest, user: AuthUser=Depends(require_student)):
    return public_session(execute(repository.revoke_artifact,session_id,user.id,artifact_id,payload.expected_version))


@router.post("/sessions/{session_id}/cancel",dependencies=[Depends(enabled)])
def cancel(session_id: str,payload: ControlRequest,user: AuthUser=Depends(require_student)):
    return public_session(execute(repository.cancel,session_id,user.id,payload.expected_version))


@router.post("/sessions/{session_id}/recover",dependencies=[Depends(enabled)])
def recover(session_id: str,payload: ControlRequest,user: AuthUser=Depends(require_student)):
    return public_session(execute(repository.recover,session_id,user.id,payload.expected_version))


@router.get("/sessions/{session_id}/report",dependencies=[Depends(enabled)])
def get_report(session_id: str,user: AuthUser=Depends(require_student)):
    result=execute(repository.get,session_id,user.id)
    return {"status":result["status"],"report":result["report"]}


@router.get("/sessions/{session_id}/events",dependencies=[Depends(enabled)])
def events(session_id: str,after: int=Query(default=0,ge=0),last_event_id: str|None=Header(default=None),user: AuthUser=Depends(require_student)):
    if last_event_id:
        try:
            after=max(after,int(last_event_id))
        except ValueError:
            raise HTTPException(400,"无效的事件游标") from None
    rows=execute(repository.events,session_id,user.id,after)
    # Finite replay batches: reconnect/polling only reads durable events, never
    # starts a new model run. Sequence is the SSE resume cursor.
    def stream():
        for row in rows:
            if row["event_type"] in {"task_ready", "report_ready"}:
                # Historical snapshots may contain withdrawn evidence. Events
                # signal changes; clients read the current authorized projection.
                row["data"] = {"refresh_required":True}
            yield f"id: {row['sequence']}\nevent: {row['event_type']}\ndata: {json.dumps(row,ensure_ascii=False)}\n\n"
        yield "retry: 2000\n\n"
    return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})
