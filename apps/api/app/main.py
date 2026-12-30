from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import asyncio
from contextlib import suppress

from app.api.router import api_router
from app.core.config import get_settings
from app.services.simulation_service import SimulationEvaluationUnavailable

settings = get_settings()
app = FastAPI(title=settings.app_name, debug=settings.debug)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin).removesuffix("/") for origin in settings.cors_origins],
    allow_credentials=True,
    allow_methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-AdaptLink-Account", "Last-Event-ID"],
)


@app.get("/health")
def health_check():
    return {"status": "ok", "service": settings.app_name}


app.include_router(api_router, prefix=settings.api_prefix)

@app.exception_handler(SimulationEvaluationUnavailable)
async def evaluation_unavailable(_request, exc):
    return JSONResponse(status_code=503, content={"detail": str(exc)})

if settings.skill_shared_training_enabled and settings.database_url:
    from app.services.shared_skill_training import run_periodically

    async def start_skill_training():
        app.state.skill_training_task = asyncio.create_task(run_periodically())

    async def stop_skill_training():
        app.state.skill_training_task.cancel()
        with suppress(asyncio.CancelledError):
            await app.state.skill_training_task

    app.add_event_handler("startup", start_skill_training)
    app.add_event_handler("shutdown", stop_skill_training)

# v2 connections are lazy; release them cleanly during deployment shutdown.
from app.services.simulator_v2_repository import repository as simulator_v2_repository
app.add_event_handler("shutdown", simulator_v2_repository.close)
