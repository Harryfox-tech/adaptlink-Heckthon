from fastapi import APIRouter
from app.api.routes import decision, research
from app.api.routes import growth, achievement, adaptation, auth, demand, enterprise, platform_agent_tasks, recommendations, school, simulations, simulator_v2, students, transformation

api_router = APIRouter()
api_router.include_router(research.router, prefix="/organization/research", tags=["organization-research"])
api_router.include_router(decision.router, prefix="/organization/decision", tags=["organization-decision"])
api_router.include_router(adaptation.router, prefix="/organization/adaptation", tags=["organization-adaptation"])
api_router.include_router(growth.router, prefix="/students/me/growth-notes", tags=["students"])
api_router.include_router(students.router, prefix="/students", tags=["students"])
api_router.include_router(enterprise.router, prefix="/enterprise", tags=["enterprise"])
api_router.include_router(school.router, prefix="/school", tags=["school"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(simulations.router, prefix="/simulations", tags=["simulations"])
api_router.include_router(simulator_v2.router, prefix="/simulator-v2", tags=["simulator-v2"])
api_router.include_router(recommendations.router, prefix="/recommendations", tags=["recommendations"])
api_router.include_router(achievement.router, prefix="/achievements", tags=["achievements"])
api_router.include_router(transformation.router, prefix="/transformation", tags=["transformation"])
api_router.include_router(demand.router, prefix="/demands", tags=["demands"])
api_router.include_router(platform_agent_tasks.router, prefix="/platform-agent/tasks", tags=["platform-agent"])
