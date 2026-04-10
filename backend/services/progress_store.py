"""
In-memory progress store for background job tracking.
"""
from typing import Dict, Any, Optional
import threading

_store: Dict[str, Dict[str, Any]] = {}
_lock = threading.Lock()


def init_job(job_id: str) -> None:
    with _lock:
        _store[job_id] = {
            "percent": 0,
            "stage": "queued",
            "message": "Oczekiwanie na przetwarzanie...",
            "error": None,
        }


def update_progress(job_id: str, percent: int, stage: str, message: str) -> None:
    with _lock:
        if job_id in _store:
            _store[job_id].update({
                "percent": percent,
                "stage": stage,
                "message": message,
                "error": None,
            })


def set_error(job_id: str, message: str) -> None:
    with _lock:
        if job_id in _store:
            _store[job_id].update({
                "stage": "error",
                "error": message,
            })


def get_progress(job_id: str) -> Optional[Dict[str, Any]]:
    with _lock:
        return _store.get(job_id)


def clear_job(job_id: str) -> None:
    with _lock:
        _store.pop(job_id, None)
