"""Robustness tests for the supervised subprocess adapter (ADR-0002).

Drives :class:`ProcessAdapter` against a configurable fake adapter that
misbehaves in controlled ways: malformed JSON, oversized messages, crashes,
hangs (timeouts) and error envelopes. Verifies the supervisor surfaces clean,
typed errors instead of hanging or corrupting state.
"""
from __future__ import annotations

import sys

import pytest

from continuitylab.adapters.process import ProcessAdapter
from continuitylab.core.errors import (
    AdapterCrashedError,
    AdapterError,
    AdapterTimeoutError,
)

FAKE_ADAPTER_SRC = r"""
import json, os, sys, time

MODE = os.environ.get("FAKE_MODE", "ok")

def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()

def hello_result(rid):
    return {"cl_protocol": 1, "type": "response", "id": rid, "ok": True, "result": {
        "engine": {"name": "fake", "version": "0"},
        "game": {"id": "fake", "version": "1"},
        "save_schema_version": "1",
        "capabilities": {},
        "profile": {"schema": "cl-game-profile/1", "game_id": "fake"},
        "protocol_version": 1}}

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    req = json.loads(line)
    rid = req.get("id")
    method = req.get("method")
    if method == "hello":
        send(hello_result(rid))
        if MODE == "stall":
            # Answer hello, then never read stdin again: the supervisor's
            # bounded stdin write must expire and kill the process
            # (RELEASE_AUDIT F-26 regression guard).
            time.sleep(3600)
        continue
    if method == "terminate":
        send({"cl_protocol": 1, "type": "response", "id": rid, "ok": True, "result": {}})
        break
    if MODE == "malformed":
        sys.stdout.write("this is not json\n")
        sys.stdout.flush()
        send({"cl_protocol": 1, "type": "response", "id": rid, "ok": True, "result": {"ok": True}})
    elif MODE == "oversized":
        sys.stdout.write("x" * (17 * 1024 * 1024) + "\n")
        sys.stdout.flush()
        break
    elif MODE == "crash":
        os._exit(1)
    elif MODE == "hang":
        time.sleep(30)
    elif MODE == "error":
        send({"cl_protocol": 1, "type": "response", "id": rid, "ok": False,
              "error": {"code": "E_CL_TEST", "message": "boom", "details": {}}})
    else:
        send({"cl_protocol": 1, "type": "response", "id": rid, "ok": True, "result": {"ok": True}})
"""


def _adapter(tmp_path, mode: str, *, request_timeout: float = 2.0) -> ProcessAdapter:
    script = tmp_path / f"fake_{mode}.py"
    script.write_text(FAKE_ADAPTER_SRC)
    adapter = ProcessAdapter(
        [sys.executable, str(script)],
        workdir=tmp_path,
        env={"FAKE_MODE": mode},
        startup_timeout=10.0,
        request_timeout=request_timeout,
        shutdown_timeout=2.0,
        name=f"fake-{mode}",
    )
    adapter.start()
    return adapter


def test_ok_mode_roundtrip(tmp_path):
    adapter = _adapter(tmp_path, "ok")
    try:
        assert adapter.request("health") == {"ok": True}
    finally:
        adapter.kill()


def test_malformed_line_is_skipped_and_recorded(tmp_path):
    adapter = _adapter(tmp_path, "malformed")
    try:
        # The malformed line is skipped (protocol_error recorded) and the valid
        # response that follows is still delivered.
        assert adapter.request("health") == {"ok": True}
        events = adapter.events
        assert any(e["event"] == "protocol_error" for e in events)
    finally:
        adapter.kill()


def test_oversized_message_closes_connection(tmp_path):
    adapter = _adapter(tmp_path, "oversized")
    try:
        with pytest.raises(AdapterCrashedError):
            adapter.request("health")
        protocol_errors = [
            e for e in adapter.events if e["event"] == "protocol_error"
        ]
        assert protocol_errors, "no protocol_error recorded"
        # Pin the size-cap path specifically: without the MAX_MESSAGE_BYTES
        # check the oversized line would surface as a JSON parse error
        # instead (RELEASE_AUDIT F-10b regression guard).
        messages = [e["data"].get("message", "") for e in protocol_errors]
        assert any("oversized" in m for m in messages), messages
    finally:
        adapter.kill()


def test_crash_raises_adapter_crashed(tmp_path):
    adapter = _adapter(tmp_path, "crash")
    try:
        with pytest.raises(AdapterCrashedError):
            adapter.request("health")
    finally:
        adapter.kill()


def test_hang_raises_timeout(tmp_path):
    adapter = _adapter(tmp_path, "hang", request_timeout=0.5)
    try:
        with pytest.raises(AdapterTimeoutError):
            adapter.request("health", timeout=0.5)
    finally:
        adapter.kill()


def test_error_envelope_raises_adapter_error(tmp_path):
    adapter = _adapter(tmp_path, "error")
    try:
        with pytest.raises(AdapterError) as exc_info:
            adapter.request("health")
        assert "E_CL_TEST" in str(exc_info.value)
    finally:
        adapter.kill()

def test_stdin_write_timeout_kills_stalled_adapter(tmp_path):
    script = tmp_path / "fake_stall.py"
    script.write_text(FAKE_ADAPTER_SRC)
    adapter = ProcessAdapter(
        [sys.executable, str(script)],
        workdir=tmp_path,
        env={"FAKE_MODE": "stall"},
        startup_timeout=10.0,
        request_timeout=5.0,
        shutdown_timeout=2.0,
        stdin_write_timeout=0.5,
        name="fake-stall",
    )
    adapter.start()
    try:
        with pytest.raises(AdapterTimeoutError) as exc:
            # 300 KB payload exceeds the OS pipe buffer; a stalled reader
            # blocks the write until the bounded write timeout expires.
            adapter.request("health", {"pad": "x" * 300_000})
        assert "stdin" in str(exc.value)
        assert adapter._proc.poll() is not None, "stalled adapter not killed"
    finally:
        adapter.kill()
