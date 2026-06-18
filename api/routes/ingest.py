import os
import uuid
import asyncio
from pathlib import Path
from typing import Dict, Any

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks
from pydantic import BaseModel
from loguru import logger

from auth.rbac import require_permission, get_current_user
from auth.models import TokenData, Role
from ingestion.pipeline import IngestionPipeline
from retrieval.vectorstore import get_collection_stats
from config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/ingest", tags=["ingestion"])

# Track background job status in memory (use Redis in production)
_JOB_STATUS: Dict[str, Dict] = {}


class DeleteRequest(BaseModel):
    source_name: str


@router.post("/upload")
async def upload_and_ingest(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    department: str = Form(default="public"),
    use_gemini_vision: bool = Form(default=False),
    current_user: TokenData = Depends(require_permission("ingest")),
):
    """
    Upload a document and trigger async ingestion.
    Editors can only tag their own departments.
    Returns a job_id for polling status.
    """
    # RBAC: Editors can only ingest to their own departments
    if current_user.role != Role.ADMIN:
        if department not in current_user.departments:
            raise HTTPException(
                status_code=403,
                detail=f"You can only ingest to your departments: {current_user.departments}",
            )

    # Validate file type
    allowed_ext = {".pdf", ".docx", ".pptx", ".txt", ".html", ".md",
                   ".mp3", ".wav", ".m4a", ".mp4"}
    ext = Path(file.filename).suffix.lower()
    if ext not in allowed_ext:
        raise HTTPException(status_code=400, detail=f"File type '{ext}' not supported")

    # Validate file size
    file_bytes = await file.read()
    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > settings.max_file_size_mb:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f}MB). Max: {settings.max_file_size_mb}MB",
        )

    # Save file
    settings.ensure_dirs()
    safe_name = f"{uuid.uuid4().hex[:8]}_{file.filename}"
    file_path = os.path.join(settings.upload_dir, safe_name)
    with open(file_path, "wb") as f:
        f.write(file_bytes)

    # Create job
    job_id = uuid.uuid4().hex
    _JOB_STATUS[job_id] = {
        "job_id": job_id,
        "filename": file.filename,
        "stage": "queued",
        "progress": 0,
        "department": department,
        "uploaded_by": current_user.username,
        "result": None,
        "error": None,
    }

    # Run ingestion in background
    background_tasks.add_task(
        _run_ingestion, job_id, file_path, department, use_gemini_vision
    )

    logger.info(f"Ingestion job {job_id} queued for {file.filename} by {current_user.username}")
    return {"job_id": job_id, "filename": file.filename, "status": "queued"}


def _run_ingestion(job_id: str, file_path: str, department: str, use_gemini: bool):
    """Background task: run full ingestion pipeline."""
    def progress(stage: str, pct: int):
        _JOB_STATUS[job_id]["stage"] = stage
        _JOB_STATUS[job_id]["progress"] = pct

    try:
        pipeline = IngestionPipeline(use_gemini_vision=use_gemini)
        result = pipeline.ingest_file(file_path, department=department, progress_callback=progress)
        _JOB_STATUS[job_id]["stage"] = "done"
        _JOB_STATUS[job_id]["progress"] = 100
        _JOB_STATUS[job_id]["result"] = result
    except Exception as e:
        logger.error(f"Ingestion job {job_id} failed: {e}")
        _JOB_STATUS[job_id]["stage"] = "error"
        _JOB_STATUS[job_id]["error"] = str(e)


@router.get("/status/{job_id}")
async def get_job_status(
    job_id: str,
    current_user: TokenData = Depends(get_current_user),
):
    """Poll the status of an ingestion job."""
    job = _JOB_STATUS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/documents")
async def list_documents(
    current_user: TokenData = Depends(get_current_user),
):
    """List all ingested documents visible to the current user."""
    pipeline = IngestionPipeline()
    all_docs = pipeline.list_documents()

    # Filter by user's departments unless admin
    if current_user.role != Role.ADMIN:
        allowed = set(current_user.departments + ["public"])
        all_docs = [d for d in all_docs if d.get("department", "public") in allowed]

    return {"documents": all_docs, "total": len(all_docs)}


@router.delete("/documents")
async def delete_document(
    request: DeleteRequest,
    current_user: TokenData = Depends(require_permission("delete")),
):
    """Delete all chunks of a document by name (Admin only)."""
    pipeline = IngestionPipeline()
    deleted = pipeline.delete_document(request.source_name)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found or already deleted")
    return {"message": f"Deleted all chunks for: {request.source_name}"}


@router.get("/stats")
async def get_stats(
    current_user: TokenData = Depends(get_current_user),
):
    """Get vector store statistics."""
    return get_collection_stats()
