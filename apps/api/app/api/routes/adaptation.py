from __future__ import annotations

import csv
import io
import json
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from app.api.deps.platform_auth import require_platform_user
from app.schemas.auth import AuthUser
from app.schemas.adaptation import AdaptationWorkspace, DatasetKind, DatasetSchema, WorkspaceRevisionRequest, WorkspaceSaveRequest
from app.services import adaptation_service as service


def require_organization(user: AuthUser = Depends(require_platform_user)) -> AuthUser:
    if user.role not in {"school", "enterprise"}:
        raise HTTPException(status_code=403, detail="仅高校与企业账号可使用适配准备工作区")
    return user


router = APIRouter(dependencies=[Depends(require_organization)])


def _call(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except service.WorkspaceConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except service.WorkspaceStorageError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.get("/schemas", response_model=list[DatasetSchema])
def schemas():
    return service.dataset_schemas()


@router.get("/curriculum-records")
def curriculum_records(user: AuthUser = Depends(require_organization)):
    return {"items": _call(service.get_curriculum_records, user.id, user.role)}


@router.get("/capabilities")
def capabilities():
    from app.core.config import get_settings
    settings = get_settings()
    return {"curriculum_suggestions": settings.ai_provider == "openai" and bool(settings.openai_api_key)}


@router.get("/templates/{kind}")
def template(kind: DatasetKind):
    schema = next(item for item in service.dataset_schemas() if item.kind == kind)
    out = io.StringIO(newline="")
    csv.writer(out).writerow([*schema.required_fields, *schema.optional_fields])
    return Response(content=("\ufeff" + out.getvalue()).encode("utf-8"), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="adaptlink-{kind}-template.csv"', "Cache-Control": "no-store"})


@router.get("", response_model=AdaptationWorkspace)
def workspace(user: AuthUser = Depends(require_organization)):
    return _call(service.get_workspace, user.id, user.role)


@router.put("", response_model=AdaptationWorkspace)
def save(payload: WorkspaceSaveRequest, user: AuthUser = Depends(require_organization)):
    return _call(service.save_workspace, user.id, user.role, payload)


@router.post("/datasets", response_model=AdaptationWorkspace)
async def upload(
    kind: Annotated[DatasetKind, Form()], revision: Annotated[int, Form(ge=0)],
    source_name: Annotated[str, Form(min_length=1, max_length=200)],
    file: Annotated[UploadFile, File()], source_url: Annotated[str, Form(max_length=2000)] = "",
    user: AuthUser = Depends(require_organization),
):
    try:
        content = await file.read(service.MAX_IMPORT_BYTES + 1)
        return await run_in_threadpool(_call, service.import_dataset, user.id, user.role, revision, kind, file.filename or "", content, source_name, source_url)
    finally:
        await file.close()


@router.delete("/datasets/{dataset_id}", response_model=AdaptationWorkspace)
def remove(dataset_id: str, payload: WorkspaceRevisionRequest, user: AuthUser = Depends(require_organization)):
    return _call(service.remove_dataset, user.id, user.role, payload.revision, dataset_id)


@router.post("/check", response_model=AdaptationWorkspace)
def check(payload: WorkspaceRevisionRequest, user: AuthUser = Depends(require_organization)):
    return _call(service.check_workspace, user.id, user.role, payload.revision)


@router.get("/export")
def export(user: AuthUser = Depends(require_organization)):
    result = _call(service.get_workspace, user.id, user.role)
    if result.storage_status == "unavailable":
        raise HTTPException(status_code=503, detail=result.storage_message)
    output = {"document_type": "adaptation_preparation", "notice": "本文件是准备记录，不包含尚未执行的匹配分数或就业预测。", "workspace": result.model_dump(mode="json", exclude={"owner_id"})}
    return Response(content=json.dumps(output, ensure_ascii=False, indent=2), media_type="application/json", headers={"Content-Disposition": 'attachment; filename="adaptlink-preparation.json"', "Cache-Control": "no-store"})
