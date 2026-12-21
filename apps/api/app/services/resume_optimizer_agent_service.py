"""Both streaming and ordinary resume routes use the same bounded review."""
import json
from typing import Iterator
from app.schemas.resume_optimizer import ResumeOptimizeRequest, ResumeOptimizeResponse
from app.services.resume_evidence_service import propose_resume


def optimize_resume_with_agent(payload: ResumeOptimizeRequest) -> ResumeOptimizeResponse:
    return propose_resume(payload)


def optimize_resume_agent_stream(payload: ResumeOptimizeRequest) -> Iterator[str]:
    yield 'event: trace\ndata: '+json.dumps({'line':'正在核对简历原文，生成有依据的修改建议。'},ensure_ascii=False)+'\n\n'
    try:
        result=propose_resume(payload)
    except Exception:
        yield 'event: error\ndata: '+json.dumps({'error':'本次简历核对未完成，原文未修改，请稍后重试。'},ensure_ascii=False)+'\n\n'
        return
    body={
        'optimizedResume':result.optimized_resume,'proposedResume':result.proposed_resume,
        'evidenceChanges':result.evidence_changes,'requiresConfirmation':True,
        'originalScore':None,'finalScore':None,'improvementHistory':[],
        'modificationLog':result.modification_log,'suggestedModifications':result.suggested_resume_modifications,
        'reasoningTrace':[],'engine':result.engine,
    }
    yield 'event: result\ndata: '+json.dumps(body,ensure_ascii=False)+'\n\n'
