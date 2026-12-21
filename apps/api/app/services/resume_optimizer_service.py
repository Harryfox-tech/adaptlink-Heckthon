"""Compatibility entry point for source-based resume review."""
from app.schemas.resume_optimizer import ResumeOptimizeRequest, ResumeOptimizeResponse
from app.services.resume_evidence_service import propose_resume


def optimize_resume(payload: ResumeOptimizeRequest) -> ResumeOptimizeResponse:
    return propose_resume(payload)
