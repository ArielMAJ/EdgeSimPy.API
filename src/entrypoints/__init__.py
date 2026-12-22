from fastapi.routing import APIRouter

from src.entrypoints import run_entrypoint

router = APIRouter()
router.include_router(run_entrypoint.router, prefix="/simulation", tags=["Simulation"])

__all__ = ["router"]
