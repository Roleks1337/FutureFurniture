"""
STEP file upload endpoint.
POST /api/step/upload
"""
import json
import logging
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from models.schemas import UploadResponse
from services import progress_store
from services.cad_processor import triangulate_step

logger = logging.getLogger(__name__)
router = APIRouter()

UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", "./uploads"))
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE_MB", "50")) * 1024 * 1024
ALLOWED_EXTENSIONS = {".step", ".stp"}


def _process_step_file(job_id: str, step_path: str):
    """Background task: triangulate STEP and save geometry JSON."""
    try:
        def on_progress(percent, stage, message):
            progress_store.update_progress(job_id, percent, stage, message)

        progress_store.update_progress(job_id, 5, "loading", "Wczytywanie pliku STEP...")

        geometry = triangulate_step(step_path, job_id, progress_callback=on_progress)

        # Save geometry to disk
        output_path = UPLOADS_DIR / job_id / "geometry.json"
        with open(output_path, "w") as f:
            json.dump(geometry, f)

        progress_store.update_progress(job_id, 100, "done", f"Gotowe! Znaleziono {geometry['partCount']} części.")
        logger.info(f"Job {job_id}: triangulation complete, {geometry['partCount']} parts")

    except Exception as e:
        logger.error(f"Job {job_id} failed: {e}", exc_info=True)
        progress_store.set_error(job_id, str(e))


@router.post("/upload", response_model=UploadResponse)
async def upload_step(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    """Upload a STEP/STP file and start background processing."""
    # Validate extension
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Nieprawidłowy format pliku. Obsługiwane: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    # Read file and validate size
    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"Plik za duży. Maksymalny rozmiar: {MAX_FILE_SIZE // (1024*1024)} MB"
        )

    # Create job directory
    job_id = str(uuid.uuid4())
    job_dir = UPLOADS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # Save uploaded file
    step_path = job_dir / "model.step"
    with open(step_path, "wb") as f:
        f.write(content)

    # Initialize progress tracking
    progress_store.init_job(job_id)

    # Start background processing
    background_tasks.add_task(_process_step_file, job_id, str(step_path))

    logger.info(f"Job {job_id}: uploaded {file.filename} ({len(content) // 1024} KB)")

    return UploadResponse(
        jobId=job_id,
        status="processing",
        message="Plik przesłany. Przetwarzanie w toku...",
    )


@router.get("/geometry/{job_id}")
async def get_geometry(job_id: str):
    """Retrieve computed geometry JSON for a job."""
    geom_path = UPLOADS_DIR / job_id / "geometry.json"
    if not geom_path.exists():
        progress = progress_store.get_progress(job_id)
        if progress is None:
            raise HTTPException(status_code=404, detail="Job not found")
        if progress.get("stage") == "error":
            raise HTTPException(status_code=500, detail=progress.get("error"))
        raise HTTPException(status_code=202, detail="Processing in progress")

    with open(geom_path) as f:
        return json.load(f)
