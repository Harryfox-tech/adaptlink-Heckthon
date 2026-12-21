from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.routes.adaptation import _call, require_organization
from app.analysis.contracts import AnalysisConfig, configuration_template
from app.schemas.auth import AuthUser
from app.services import decision_service as service

router=APIRouter(dependencies=[Depends(require_organization)])


class ConfigurationRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    revision:int=Field(ge=0)
    configuration:AnalysisConfig


class RunRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    revision:int=Field(ge=0)
    request_key:str=Field(min_length=16,max_length=100,pattern=r"^[A-Za-z0-9_-]+$")


@router.get("")
def state(user:AuthUser=Depends(require_organization)):
    return _call(service.state,user.id,user.role)


@router.get("/configuration-template")
def template():
    import json
    return Response(json.dumps(configuration_template(),ensure_ascii=False,indent=2),media_type="application/json",headers={"Content-Disposition":'attachment; filename="analysis-configuration.json"',"Cache-Control":"no-store"})


@router.get("/configuration-schema")
def schema(): return AnalysisConfig.model_json_schema()


@router.put("/configuration")
def save(payload:ConfigurationRequest,user:AuthUser=Depends(require_organization)):
    return _call(service.save_configuration,user.id,user.role,payload.revision,payload.configuration.model_dump(mode="json"))


@router.post("/runs",status_code=202)
def start(payload:RunRequest,user:AuthUser=Depends(require_organization)):
    result,new=_call(service.start,user.id,user.role,payload.revision,payload.request_key)
    if new: service.enqueue(user.id,user.role,result["id"])
    return result


@router.post("/runs/{run_id}/resume",status_code=202)
def resume(run_id:str,user:AuthUser=Depends(require_organization)):
    _call(service.resume,user.id,user.role,run_id)
    service.enqueue(user.id,user.role,run_id)
    return _call(service.state,user.id,user.role)


@router.get("/runs/{run_id}/export")
def export(run_id:str,user:AuthUser=Depends(require_organization)):
    from app.analysis.export import bundle
    snapshot,config,result=_call(service.export_inputs,user.id,user.role,run_id)
    return Response(bundle(snapshot,config,result),media_type="application/zip",headers={"Content-Disposition":'attachment; filename="adaptlink-decision-evidence.zip"',"Cache-Control":"no-store"})
