import json
import os
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from pydantic import BaseModel
from loguru import logger

from auth.rbac import require_role
from auth.models import TokenData, Role
from retrieval.vectorstore import get_collection_stats
from config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/admin", tags=["admin"])

# In-memory eval results cache
_EVAL_RESULTS: dict = {}
_EVAL_RUNNING: bool = False


@router.get("/stats")
async def admin_stats(
    current_user: TokenData = Depends(require_role(Role.ADMIN)),
):
    """Dashboard statistics for admin."""
    vs_stats = get_collection_stats()
    return {
        "vector_store": vs_stats,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.post("/eval/run")
async def run_evaluation(
    background_tasks: BackgroundTasks,
    current_user: TokenData = Depends(require_role(Role.ADMIN)),
):
    """Trigger a RAGAS evaluation run in the background."""
    global _EVAL_RUNNING
    if _EVAL_RUNNING:
        raise HTTPException(status_code=409, detail="Evaluation is already running")

    background_tasks.add_task(_run_ragas_eval)
    return {"message": "RAGAS evaluation started", "status": "running"}


@router.get("/eval/results")
async def get_eval_results(
    current_user: TokenData = Depends(require_role(Role.ADMIN)),
):
    """Get the latest RAGAS evaluation results."""
    results_dir = Path(settings.eval_results_path)
    result_files = sorted(results_dir.glob("eval_*.json"), reverse=True)

    if not result_files:
        return {"message": "No evaluation results yet. Run /eval/run first.", "results": []}

    latest = json.loads(result_files[0].read_text())
    return {
        "latest": latest,
        "total_runs": len(result_files),
        "is_running": _EVAL_RUNNING,
    }


@router.get("/eval/status")
async def get_eval_status(
    current_user: TokenData = Depends(require_role(Role.ADMIN)),
):
    return {"is_running": _EVAL_RUNNING, "last_result": _EVAL_RESULTS}


def _run_ragas_eval():
    """Background task: run RAGAS evaluation against golden dataset."""
    global _EVAL_RUNNING, _EVAL_RESULTS
    _EVAL_RUNNING = True

    try:
        from evaluation.ragas_eval import run_evaluation
        results = run_evaluation()
        _EVAL_RESULTS = results

        # Save to disk
        Path(settings.eval_results_path).mkdir(parents=True, exist_ok=True)
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        out_path = Path(settings.eval_results_path) / f"eval_{timestamp}.json"
        out_path.write_text(json.dumps(results, indent=2))
        logger.success(f"RAGAS eval complete. Results saved to {out_path}")

    except Exception as e:
        logger.error(f"RAGAS eval failed: {e}")
        _EVAL_RESULTS = {"error": str(e)}
    finally:
        _EVAL_RUNNING = False
