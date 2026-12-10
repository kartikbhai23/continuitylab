"""Job manager lifecycle tests (RELEASE_AUDIT F-27 regression guard).

Shutdown must stay bounded even when a worker thread is stuck, so process
exit never waits indefinitely on a misbehaving job (SECURITY.md §4.4).
"""
from __future__ import annotations

import threading
import time

from continuitylab.api.jobs import JobManager


def test_shutdown_is_bounded_while_job_running():
    manager = JobManager(max_workers=1)
    release = threading.Event()
    started = threading.Event()

    def block(job):
        started.set()
        release.wait(10)
        return "done"

    manager.submit("test", block, {})
    assert started.wait(5), "worker never started"
    began = time.monotonic()
    manager.shutdown(timeout=0.3)
    elapsed = time.monotonic() - began
    release.set()
    assert elapsed < 1.5, f"shutdown not bounded: {elapsed:.2f}s"
