"""Supervised subprocess adapter client (ADR-0002).

Launches a game adapter process, speaks newline-delimited JSON over its stdio,
and supervises it: bounded startup, per-request timeouts, stderr captured to a
log file, kill + cleanup on failure, and a clean ``terminate`` handshake.
"""
from __future__ import annotations

import atexit
import json
import os
import queue
import subprocess
import threading
import time
import weakref
from pathlib import Path
from typing import Any, Callable

from ..core.errors import (
    AdapterCrashedError,
    AdapterError,
    AdapterTimeoutError,
    ProtocolError,
)
from .protocol import (
    M_HELLO,
    M_TERMINATE,
    MAX_MESSAGE_BYTES,
    HelloResult,
    make_request,
    parse_message,
    validate_hello_result,
)

_request_counter = 0
_counter_lock = threading.Lock()

#: Live adapters, for last-resort cleanup at interpreter exit so a crashed or
#: abruptly terminated server does not orphan Godot/adapter subprocesses.
#: WeakSet: closed adapters drop out automatically.
_LIVE_ADAPTERS: "weakref.WeakSet[ProcessAdapter]" = weakref.WeakSet()


def _kill_live_adapters() -> None:
    for adapter in list(_LIVE_ADAPTERS):
        try:
            adapter.kill()
        except Exception:  # noqa: BLE001 - best-effort cleanup at exit
            pass


atexit.register(_kill_live_adapters)


def _next_request_id() -> str:
    global _request_counter
    with _counter_lock:
        _request_counter += 1
        return f"req-{_request_counter}"


class ProcessAdapter:
    """AdapterClient backed by a supervised subprocess."""

    def __init__(
        self,
        command: list[str],
        *,
        workdir: Path,
        env: dict[str, str] | None = None,
        startup_timeout: float = 60.0,
        request_timeout: float = 30.0,
        shutdown_timeout: float = 10.0,
        stdin_write_timeout: float = 10.0,
        log_path: Path | None = None,
        on_event: Callable[[dict[str, Any]], None] | None = None,
        name: str = "adapter",
    ) -> None:
        self.command = [str(c) for c in command]
        self.workdir = Path(workdir)
        self.env = env or {}
        self.startup_timeout = startup_timeout
        self.request_timeout = request_timeout
        self.shutdown_timeout = shutdown_timeout
        self.stdin_write_timeout = stdin_write_timeout
        self.log_path = Path(log_path) if log_path else self.workdir / f"{name}.stderr.log"
        self.on_event = on_event
        self.name = name
        _LIVE_ADAPTERS.add(self)

        self._proc: subprocess.Popen | None = None
        self._reader_thread: threading.Thread | None = None
        self._responses: dict[str, queue.Queue] = {}
        self._responses_lock = threading.Lock()
        self._events: list[dict[str, Any]] = []
        self._alive = False
        self._hello: HelloResult | None = None
        self._stderr_tail: list[str] = []

    # -- lifecycle -----------------------------------------------------------

    @property
    def log_file(self) -> Path:
        return self.log_path

    def start(self) -> HelloResult:
        """Start the process and perform the ``hello`` handshake."""
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, **self.env}
        try:
            log_fh = open(self.log_path, "ab")
        except OSError as exc:
            raise AdapterError(f"cannot open adapter log {self.log_path}: {exc}") from exc
        try:
            self._proc = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=log_fh,
                cwd=str(self.workdir),
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,  # line buffered
            )
        except OSError as exc:
            log_fh.close()
            raise AdapterError(f"failed to launch adapter {self.command[0]!r}: {exc}") from exc
        self._alive = True
        self._reader_thread = threading.Thread(
            target=self._read_loop, args=(self._proc.stdout, log_fh), daemon=True
        )
        self._reader_thread.start()
        try:
            self._hello = self.hello(timeout=self.startup_timeout)
        except Exception:
            self.kill()
            raise
        return self._hello

    @property
    def hello_result(self) -> HelloResult | None:
        return self._hello

    def _read_loop(self, stdout, log_fh) -> None:
        try:
            while True:
                line = stdout.readline(MAX_MESSAGE_BYTES + 1)
                if not line:
                    break
                if len(line.encode("utf-8", errors="replace")) > MAX_MESSAGE_BYTES:
                    self._record_event({
                        "event": "protocol_error",
                        "data": {"message": "adapter wrote an oversized message"},
                    })
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    envelope = parse_message(line)
                except ProtocolError as exc:
                    self._record_event({
                        "event": "protocol_error",
                        "data": {"message": str(exc), "raw": line[:500]},
                    })
                    continue
                if envelope.type == "response" and envelope.id:
                    with self._responses_lock:
                        q = self._responses.get(envelope.id)
                    if q is not None:
                        q.put(envelope)
                elif envelope.type == "event" and envelope.event:
                    self._record_event({"event": envelope.event, "data": envelope.result})
        finally:
            try:
                log_fh.close()
            except OSError:
                pass
            self._alive = False
            # wake any waiters
            with self._responses_lock:
                for q in self._responses.values():
                    q.put(None)

    def _record_event(self, event: dict[str, Any]) -> None:
        self._events.append(event)
        if self.on_event:
            try:
                self.on_event(event)
            except Exception:
                pass  # event consumers must not break the adapter

    @property
    def events(self) -> list[dict[str, Any]]:
        return list(self._events)

    # -- request/response -----------------------------------------------------

    def request(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        if not self._alive or self._proc is None or self._proc.poll() is not None:
            raise AdapterCrashedError(
                f"adapter process {self.name!r} is not running",
                details={"stderr_tail": self._stderr_text()},
            )
        timeout = timeout if timeout is not None else self.request_timeout
        request_id = _next_request_id()
        message = make_request(request_id, method, params)
        q: queue.Queue = queue.Queue()
        with self._responses_lock:
            self._responses[request_id] = q
        line = json.dumps(message, separators=(",", ":"), ensure_ascii=True) + "\n"
        # Bounded stdin write: an adapter that stops reading its stdin fills
        # the OS pipe buffer and a plain write() would block the calling job
        # thread forever. Write on a worker thread with a deadline; on expiry
        # terminate the unresponsive adapter so the job thread is released.
        write_errors: list[BaseException] = []

        def _write_stdin() -> None:
            try:
                self._proc.stdin.write(line)
                self._proc.stdin.flush()
            except BaseException as exc:  # re-raised on the calling thread
                write_errors.append(exc)

        writer = threading.Thread(
            target=_write_stdin, name=f"cl-stdin-{self.name}", daemon=True
        )
        writer.start()
        writer.join(timeout=self.stdin_write_timeout)
        if writer.is_alive():
            with self._responses_lock:
                self._responses.pop(request_id, None)
            self.kill()
            raise AdapterTimeoutError(
                f"adapter {self.name!r} stopped reading stdin; "
                f"write timed out after {self.stdin_write_timeout}s"
            )
        if write_errors:
            with self._responses_lock:
                self._responses.pop(request_id, None)
            raise AdapterError(
                f"failed to write to adapter stdin: {write_errors[0]}"
            ) from write_errors[0]

        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                with self._responses_lock:
                    self._responses.pop(request_id, None)
                raise AdapterTimeoutError(
                    f"adapter {self.name!r} did not answer {method!r} within {timeout}s",
                    details={"method": method, "timeout": timeout},
                )
            try:
                envelope = q.get(timeout=min(remaining, 0.2))
            except queue.Empty:
                if self._proc.poll() is not None:
                    with self._responses_lock:
                        self._responses.pop(request_id, None)
                    raise AdapterCrashedError(
                        f"adapter {self.name!r} exited (code {self._proc.returncode}) "
                        f"while waiting for {method!r}",
                        details={"stderr_tail": self._stderr_text()},
                    )
                continue
            with self._responses_lock:
                self._responses.pop(request_id, None)
            if envelope is None:
                raise AdapterCrashedError(
                    f"adapter {self.name!r} connection closed while waiting for {method!r}",
                    details={"stderr_tail": self._stderr_text()},
                )
            if envelope.error:
                raise AdapterError(
                    f"adapter error for {method!r}: [{envelope.error.code}] "
                    f"{envelope.error.message}",
                    details=envelope.error.details,
                )
            return envelope.result

    def hello(self, timeout: float | None = None) -> HelloResult:
        timeout = timeout if timeout is not None else self.startup_timeout
        result = self.request(M_HELLO, timeout=timeout)
        return validate_hello_result(result)

    # -- shutdown --------------------------------------------------------------

    def terminate(self) -> None:
        """Clean shutdown: terminate request, wait, then kill if needed."""
        if self._proc is None or self._proc.poll() is not None:
            self._alive = False
            return
        try:
            self.request(M_TERMINATE, timeout=self.shutdown_timeout)
        except (AdapterError, AdapterTimeoutError):
            pass
        try:
            self._proc.wait(timeout=self.shutdown_timeout)
        except subprocess.TimeoutExpired:
            self.kill()

    def kill(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            try:
                self._proc.kill()
                self._proc.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                pass
        self._alive = False

    def _stderr_text(self, max_bytes: int = 4000) -> str:
        try:
            data = self.log_path.read_bytes()[-max_bytes:]
            return data.decode("utf-8", errors="replace")
        except OSError:
            return ""

    def __enter__(self) -> "ProcessAdapter":
        self.start()
        return self

    def __exit__(self, *exc_info) -> None:
        self.terminate()