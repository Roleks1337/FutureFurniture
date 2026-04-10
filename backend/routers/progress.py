"""
SSE progress streaming endpoint.
GET /api/progress/{job_id}/stream
"""
import asyncio
import json
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from services.progress_store import get_progress

logger = logging.getLogger(__name__)
router = APIRouter()


async def _event_generator(job_id: str):
    """Async generator that streams SSE progress events for a job."""
    heartbeat_counter = 0

    while True:
        progress = get_progress(job_id)

        if progress is None:
            # Job not found
            yield f'data: {json.dumps({"error": "Job not found", "stage": "error"})}\n\n'
            break

        yield f'data: {json.dumps(progress)}\n\n'

        if progress.get("stage") in ("done", "error"):
            break

        await asyncio.sleep(0.3)

        heartbeat_counter += 1
        if heartbeat_counter % 50 == 0:  # ~15s heartbeat
            yield ": keep-alive\n\n"


@router.get("/progress/{job_id}/stream")
async def stream_progress(job_id: str):
    """Stream real-time job progress via Server-Sent Events."""
    progress = get_progress(job_id)
    if progress is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    return StreamingResponse(
        _event_generator(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.get("/progress/{job_id}")
async def get_progress_snapshot(job_id: str):
    """Get a single progress snapshot (non-streaming)."""
    progress = get_progress(job_id)
    if progress is None:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return progress
