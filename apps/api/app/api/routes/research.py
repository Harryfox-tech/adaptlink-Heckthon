from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.api.routes.adaptation import _call, require_organization
from app.schemas.auth import AuthUser
from app.competition.catalog import MAX_BYTES
from app.competition.planning import PlanningRequest
from app.services import research_service as service
from app.services import planning_service
from app.services import skill_feedback_service
from app.services import curriculum_import_service as curriculum_import
from app.competition.document_intake import MAX_DOCUMENT_BYTES

router=APIRouter(dependencies=[Depends(require_organization)])


class Scope(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    start_year:int=Field(ge=1990,le=2100)
    end_year:int=Field(ge=1990,le=2100)
    family:int|None=Field(default=None,ge=0,le=19)
    source:Literal["all","listed","graduate"]="all"
    bachelor_only:bool=False
    experience:int|None=Field(default=None,ge=0,le=3)
    market_profile:str|None=Field(default=None,pattern=r"^[a-z_]{2,30}$")
    curriculum_source_id:str|None=Field(default=None,pattern=r"^[0-9a-f]{24}$")


class Query(BaseModel):
    model_config=ConfigDict(extra="forbid")
    digest:str=Field(pattern=r"^[0-9a-f]{64}$")
    scope:Scope


class Search(BaseModel):
    model_config=ConfigDict(extra="forbid")
    digest:str=Field(pattern=r"^[0-9a-f]{64}$")
    text:str=Field(min_length=2,max_length=80)
    kind:str=Field(default="all",max_length=40)


class PlanStart(Query):
    request: PlanningRequest
    request_key: str = Field(pattern=r"^[a-zA-Z0-9_-]{8,100}$")


class JobSkills(BaseModel):
    digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    market_profile: str = Field(pattern=r"^[a-z_]{2,30}$")
    description: str = Field(min_length=1, max_length=8000)
    scope: Scope | None = None
    review: bool = False


@router.post("/job-skills")
def job_skills(payload:JobSkills,user:AuthUser=Depends(require_organization)):
    scope = payload.scope.model_dump() if payload.scope else None
    return _call(service.job_skills, user.id, user.role, payload.digest, payload.market_profile, payload.description, scope, payload.review)


class SkillFeedback(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    scope: Scope | None = None
    description: str = Field(min_length=1, max_length=8000)
    market_profile: str = Field(pattern=r"^[a-z_]{2,30}$")
    key: str = Field(pattern=r"^[a-f0-9]{64}$")
    basis: str = Field(pattern=r"^[a-f0-9]{64}$")
    preferred: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    other: str = Field(pattern=r"^[a-z0-9_]{1,40}$")
    shared: bool = False


@router.put("/job-skills/feedback")
def save_skill_feedback(payload: SkillFeedback, user: AuthUser = Depends(require_organization)):
    return _call(skill_feedback_service.save, user.id, user.role, payload.model_dump())


@router.delete("/job-skills/feedback/{review_key}")
def withdraw_skill_feedback(review_key: str, user: AuthUser = Depends(require_organization)):
    return _call(skill_feedback_service.withdraw, user.id, user.role, review_key)


class SharingWithdrawal(BaseModel):
    owner_id: str = Field(min_length=1, max_length=150)


@router.post("/job-skills/stop-sharing")
def stop_skill_sharing(payload: SharingWithdrawal, user: AuthUser = Depends(require_organization)):
    return _call(skill_feedback_service.stop_sharing, user.id, user.role, payload.owner_id)


class CurriculumConfirm(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    institution:str=Field(min_length=2,max_length=120)
    major:str=Field(min_length=2,max_length=80)
    version:int=Field(ge=1990,le=2100)
    program_type:str=Field(min_length=2,max_length=80)
    demand_digest:str=Field(pattern=r'^[0-9a-f]{64}$')
    market_profile:str=Field(pattern=r'^[a-z_]{2,30}$')


class ContinuePlan(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    goal:str|None=Field(default=None,min_length=4,max_length=600)
    additional_iterations:int=Field(default=2,ge=1,le=2)
    request_key:str=Field(pattern=r'^[a-zA-Z0-9_-]{8,100}$')


@router.post('/curricula/imports')
async def curriculum_upload(file:Annotated[UploadFile,File()],user:AuthUser=Depends(require_organization)):
    try:
        content=await file.read(MAX_DOCUMENT_BYTES+1)
        item,created=await run_in_threadpool(_call,curriculum_import.create,user.id,user.role,file.filename or 'curriculum.pdf',content)
        if created or item['status']=='queued':_call(curriculum_import.enqueue,user.id,user.role,item['id'])
        return item
    finally:await file.close()


@router.get('/curricula/imports/{item_id}')
def curriculum_status(item_id:str,user:AuthUser=Depends(require_organization)):
    return _call(curriculum_import.get,user.id,user.role,item_id)


@router.post('/curricula/imports/{item_id}/resume')
def curriculum_resume(item_id:str,user:AuthUser=Depends(require_organization)):
    item=_call(curriculum_import.resume,user.id,user.role,item_id)
    _call(curriculum_import.enqueue,user.id,user.role,item_id)
    return item


@router.get('/curricula/imports/{item_id}/pages/{page}')
def curriculum_source(item_id:str,page:int,user:AuthUser=Depends(require_organization)):
    return _call(curriculum_import.source_page,user.id,user.role,item_id,page)


@router.post('/curricula/imports/{item_id}/confirm')
def curriculum_confirm(item_id:str,payload:CurriculumConfirm,user:AuthUser=Depends(require_organization)):
    metadata=payload.model_dump(exclude={'demand_digest','market_profile'})
    return _call(curriculum_import.confirm,user.id,user.role,item_id,metadata,payload.demand_digest,payload.market_profile)


@router.get("")
def state(user:AuthUser=Depends(require_organization)):return service.state(user.id,user.role)


@router.post("/catalog")
async def upload(file:Annotated[UploadFile,File()],user:AuthUser=Depends(require_organization)):
    try:
        content=await file.read(MAX_BYTES+1)
        return await run_in_threadpool(_call,service.upload,user.id,user.role,content)
    finally:await file.close()


@router.post("/query")
def query(payload:Query,user:AuthUser=Depends(require_organization)):
    return _call(service.query,user.id,user.role,payload.digest,payload.scope.model_dump())


@router.get("/planning/runs")
def planning_runs(user:AuthUser=Depends(require_organization)):
    return _call(planning_service.list_runs,user.id,user.role)


@router.post("/planning/runs")
def planning_start(payload:PlanStart,user:AuthUser=Depends(require_organization)):
    result,created=_call(planning_service.start,user.id,user.role,payload.digest,payload.scope.model_dump(),payload.request.model_dump(exclude_unset=True),payload.request_key)
    if created:planning_service.enqueue(user.id,user.role,result["id"])
    return result


@router.post('/planning/runs/{run_id}/continue')
def planning_continue(run_id:str,payload:ContinuePlan,user:AuthUser=Depends(require_organization)):
    result,created=_call(planning_service.continue_run,user.id,user.role,run_id,payload.goal,payload.additional_iterations,payload.request_key)
    if created:planning_service.enqueue(user.id,user.role,result['id'])
    return result


@router.get("/planning/runs/{run_id}")
def planning_run(run_id:str,user:AuthUser=Depends(require_organization)):
    return _call(planning_service.get,user.id,user.role,run_id)


@router.post("/planning/runs/{run_id}/resume")
def planning_resume(run_id:str,user:AuthUser=Depends(require_organization)):
    result=_call(planning_service.resume,user.id,user.role,run_id)
    planning_service.enqueue(user.id,user.role,run_id)
    return result


@router.get("/planning/runs/{run_id}/export")
def planning_export(run_id:str,user:AuthUser=Depends(require_organization)):
    return Response(_call(planning_service.export,user.id,user.role,run_id),media_type="application/zip",headers={"Cache-Control":"no-store","Content-Disposition":'attachment; filename="adaptlink-analysis-task.zip"'})


@router.get("/planning/runs/{run_id}/evidence/{evidence_id}")
def planning_evidence(run_id:str,evidence_id:str,user:AuthUser=Depends(require_organization)):
    return _call(planning_service.evidence,user.id,user.role,run_id,evidence_id)


@router.get("/{digest}/campus")
def campus(digest:str,user:AuthUser=Depends(require_organization)):return _call(service.campus,user.id,user.role,digest)


@router.get("/{digest}/reference")
def reference(digest:str,user:AuthUser=Depends(require_organization)):return _call(service.reference,user.id,user.role,digest)


@router.post("/search")
def search(payload:Search,user:AuthUser=Depends(require_organization)):return _call(service.search,user.id,user.role,payload.digest,payload.text,payload.kind)


@router.get("/{digest}/passages/{passage_id}")
def passage(digest:str,passage_id:str,user:AuthUser=Depends(require_organization)):return _call(service.passage,user.id,user.role,digest,passage_id)


@router.get("/{digest}/sources/{source_id}/pages/{page}")
def source_page(digest:str,source_id:str,page:int,user:AuthUser=Depends(require_organization)):
    return _call(service.source_page,user.id,user.role,digest,source_id,page)


@router.post("/briefs")
def brief(payload:Query,user:AuthUser=Depends(require_organization)):return _call(service.save_brief,user.id,user.role,payload.digest,payload.scope.model_dump())


@router.get("/briefs/{item_id}/export")
def export(item_id:str,user:AuthUser=Depends(require_organization)):
    return Response(_call(service.export,user.id,user.role,item_id),media_type="application/zip",headers={"Cache-Control":"no-store","Content-Disposition":'attachment; filename="adaptlink-research-evidence.zip"'})
