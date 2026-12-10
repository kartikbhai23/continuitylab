"""Job management for long-running API operations.

Runs and gate checks are synchronous in the engine; the API executes them in
worker threads and exposes status + progress events. Progress events emitted by
the orchestrator (``on_event`` callbacks) are recorded per job and broadcast to
websocket subscribers.
"""
from __future__ import annotations

import queue
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable

from ..core.models import utc_now_iso


@dataclass
class Job:
    job_id: str
    kind: str  # "run" | "gate" | "import"
    status: str  # queued | running | succeeded | failed | cancelled
    created_at: str = field(default_factory=utc_now_iso)
    started_at: str | None = None
    finished_at: str | None = None
    params: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    result: dict[str, Any] | None = None
    error: str | None = None

    def to_dict(self, include_events: bool = False) -> dict[str, Any]:
        data = {
            "job_id": self.job_id,
            "kind": self.kind,
            "status": self.status,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "params": self.params,
            "result": self.result,
            "error": self.error,
        }
        if include_events:
            data["events"] = self.events
        return data


class JobManager:
    """Bounded thread pool with per-job event recording and broadcast."""

    def __init__(self, max_workers: int = 2) -> None:
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._subscribers: list[queue.Queue] = []
        self._running: set[threading.Thread] = set()

    # -- job lifecycle --------------------------------------------------------

    def submit(self, kind: str, fn: Callable[[Job], Any], params: dict[str, Any]) -> Job:
        job = Job(job_id=f"job-{uuid.uuid4().hex[:12]}", kind=kind, status="queued", params=params)
        with self._lock:
            self._jobs[job.job_id] = job
            self._order.append(job.job_id)

        def _run() -> None:
            me = threading.current_thread()
            with self._lock:
                self._running.add(me)
            try:
                job.status = "running"
                job.started_at = utc_now_iso()
                self._broadcast({"type": "job_status", "job_id": job.job_id, "status": "running"})
                try:
                    result = fn(job)
                    job.result = result
                    job.status = "succeeded"
                except Exception as exc:  # noqa: BLE001 - surfaced to the client
                    job.error = f"{type(exc).__name__}: {exc}"
                    job.status = "failed"
                finally:
                    job.finished_at = utc_now_iso()
                    self._broadcast(
                        {"type": "job_status", "job_id": job.job_id, "status": job.status,
                         "error": job.error}
                    )
            finally:
                with self._lock:
                    self._running.discard(me)

        self._executor.submit(_run)
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def list(self, limit: int = 50) -> list[Job]:
        with self._lock:
            ids = self._order[-limit:]
            return [self._jobs[i] for i in ids if i in self._jobs]

    def emit(self, job: Job, event: str, data: dict[str, Any]) -> None:
        """Record + broadcast an orchestrator progress event for a job."""
        payload = {"type": "event", "job_id": job.job_id, "event": event, "data": data}
        with self._lock:
            job.events.append(payload)
        self._broadcast(payload)

    # -- websocket broadcast ---------------------------------------------------

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=256)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def _broadcast(self, payload: dict[str, Any]) -> None:
        with self._lock:
            subscribers = list(self._subscribers)
        for q in subscribers:
            try:
                q.put_nowait(payload)
            except queue.Full:
                # Drop for slow consumers; the client can refetch job state.
                pass

    def shutdown(self, timeout: float = 10.0) -> None:
        """Stop accepting work, cancel queued jobs and wait (bounded) for
        running ones so their adapter sessions are closed cleanly instead of
        being orphaned by process exit (SECURITY.md §4.4)."""
        self._executor.shutdown(wait=False, cancel_futures=True)
        deadline = time.monotonic() + timeout
        while True:
            with self._lock:
                running = [t for t in self._running if t.is_alive()]
            if not running or time.monotonic() >= deadline:
                return
            for thread in running:
                thread.join(timeout=max(0.0, deadline - time.monotonic()))