import json

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from app.api.deps.platform_auth import require_platform_user
from app.schemas.auth import AuthUser
from app.services.platform_agent_task_service import (
    begin_action, control_task, create_task, finish_action, get_current_task, get_task,
    save_task_messages, set_plan,
)

def require_task_user(
    user: AuthUser = Depends(require_platform_user),
    account_id: str | None = Header(default=None, alias="X-AdaptLink-Account"),
) -> AuthUser:
    if account_id is not None and user.id != account_id:
        raise HTTPException(status_code=409, detail="账号已切换，请刷新页面后继续")
    return user


router = APIRouter()


class TaskMessages(BaseModel):
    messages: list[dict] = Field(max_length=30)


class NewTaskRequest(BaseModel):
    replace: bool = False


class TaskPlanRequest(BaseModel):
    goal: str = Field(min_length=1, max_length=200)
    steps: list[str] = Field(min_length=1, max_length=7)


class TaskControlRequest(BaseModel):
    action: str
    goal: str | None = Field(default=None, max_length=200)


class BeginActionRequest(BaseModel):
    action_key: str = Field(pattern=r"^[0-9a-f-]{32,64}$")
    tool_name: str = Field(min_length=1, max_length=60)
    revision: int = Field(ge=0)
    step_index: int | None = Field(default=None, ge=0, le=6)


class FinishActionRequest(BaseModel):
    result: dict


@router.get("/current")
def current_task(user: AuthUser = Depends(require_task_user)):
    try:
        return {"task": get_current_task(user.id, user.role)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="链仔任务暂时无法读取") from exc


@router.post("")
def new_task(payload: NewTaskRequest, user: AuthUser = Depends(require_task_user)):
    try:
        return {"task": create_task(user.id, user.role, replace=payload.replace)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail="链仔任务暂时无法创建") from exc


@router.get("/{task_id}")
def task_detail(task_id: str, user: AuthUser = Depends(require_task_user)):
    try:
        task = get_task(task_id, user.id, user.role)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="链仔任务暂时无法读取") from exc
    if not task:
        raise HTTPException(status_code=404, detail="链仔任务不存在")
    return {"task": task}


@router.put("/{task_id}/plan")
def update_plan(task_id: str, payload: TaskPlanRequest, user: AuthUser = Depends(require_task_user)):
    if any(not step.strip() or len(step) > 140 for step in payload.steps):
        raise HTTPException(status_code=422, detail="计划步骤无效")
    try:
        return {"task": set_plan(task_id, user.id, user.role, payload.goal.strip(), payload.steps)}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except Exception as exc:
        raise HTTPException(status_code=503, detail="链仔计划暂时无法保存") from exc


@router.post("/{task_id}/control")
def task_control(task_id: str, payload: TaskControlRequest, user: AuthUser = Depends(require_task_user)):
    try:
        return {"task": control_task(task_id, user.id, user.role, payload.action, payload.goal)}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except Exception as exc:
        raise HTTPException(status_code=503, detail="链仔任务暂时无法修改") from exc


@router.post("/{task_id}/actions")
def start_action(task_id: str, payload: BeginActionRequest, user: AuthUser = Depends(require_task_user)):
    try:
        return begin_action(task_id, user.id, user.role, payload.action_key, payload.tool_name, payload.revision, payload.step_index)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except Exception as exc:
        raise HTTPException(status_code=503, detail="链仔操作暂时无法记录") from exc


@router.put("/{task_id}/actions/{action_key}")
def complete_action(task_id: str, action_key: str, payload: FinishActionRequest, user: AuthUser = Depends(require_task_user)):
    if len(json.dumps(payload.result, ensure_ascii=False)) > 30_000:
        raise HTTPException(status_code=413, detail="链仔操作结果过长")
    try:
        return finish_action(task_id, user.id, user.role, action_key, payload.result)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except Exception as exc:
        raise HTTPException(status_code=503, detail="链仔操作结果暂时无法保存") from exc


@router.put("/{task_id}")
def save_task(task_id: str, payload: TaskMessages, user: AuthUser = Depends(require_task_user)):
    if len(json.dumps(payload.messages, ensure_ascii=False)) > 250_000:
        raise HTTPException(status_code=413, detail="链仔对话过长，请开始新任务")
    try:
        return {"task": save_task_messages(task_id, user.id, user.role, payload.messages)}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from None
    except Exception as exc:
        raise HTTPException(status_code=503, detail="链仔任务暂时无法保存") from exc
