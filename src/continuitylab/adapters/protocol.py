"""Adapter protocol definitions (``cl_protocol: 1``).

Transport: subprocess stdio, newline-delimited JSON (ADR-0002). Every message
is one UTF-8 JSON object per line, capped at :data:`MAX_MESSAGE_BYTES`.

Full specification: ``docs/ADAPTER_PROTOCOL.md``.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from ..core.errors import ProtocolError
from ..core.models import GameProfile, StrictModel

PROTOCOL_VERSION = 1
MAX_MESSAGE_BYTES = 16 * 1024 * 1024  # 16 MiB per message

# Method names ---------------------------------------------------------------

M_HELLO = "hello"
M_HEALTH = "health"
M_LOAD_SAVE = "load_save"
M_MIGRATE_SAVE = "migrate_save"
M_ENUMERATE_ACTIONS = "enumerate_actions"
M_OBSERVE_STATE = "observe_state"
M_EXECUTE_ACTION = "execute_action"
M_CHECKPOINT = "checkpoint"
M_RESTORE_CHECKPOINT = "restore_checkpoint"
M_TERMINATE = "terminate"

KNOWN_METHODS = frozenset(
    {
        M_HELLO, M_HEALTH, M_LOAD_SAVE, M_MIGRATE_SAVE, M_ENUMERATE_ACTIONS,
        M_OBSERVE_STATE, M_EXECUTE_ACTION, M_CHECKPOINT, M_RESTORE_CHECKPOINT,
        M_TERMINATE,
    }
)


class ErrorPayload(StrictModel):
    code: str = "E_CL_ADAPTER_PROTOCOL"
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class Envelope(StrictModel):
    """The wire envelope for every protocol message."""

    cl_protocol: Literal[1] = PROTOCOL_VERSION
    type: Literal["request", "response", "event"]
    id: str | None = None
    method: str | None = None
    event: str | None = None
    params: dict[str, Any] | None = None
    result: Any = None
    ok: bool | None = None
    error: ErrorPayload | None = None

    model_config = {"extra": "forbid"}


def make_request(request_id: str, method: str, params: dict[str, Any] | None = None) -> dict:
    if method not in KNOWN_METHODS:
        raise ProtocolError(f"unknown protocol method: {method!r}")
    env = Envelope(type="request", id=request_id, method=method, params=params or {})
    return env.model_dump(exclude_none=True)


def parse_message(line: str) -> Envelope:
    """Parse and validate one wire message. Raises ProtocolError on failure."""
    import json

    line = line.strip()
    if not line:
        raise ProtocolError("empty protocol message")
    if len(line.encode("utf-8")) > MAX_MESSAGE_BYTES:
        raise ProtocolError("protocol message exceeds size limit")
    try:
        data = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"malformed JSON message: {exc}") from exc
    if not isinstance(data, dict):
        raise ProtocolError("protocol message must be a JSON object")
    try:
        return Envelope.model_validate(data)
    except Exception as exc:
        raise ProtocolError(f"invalid protocol envelope: {exc}") from exc


# Typed result helpers ---------------------------------------------------------


class HelloResult(StrictModel):
    """Validated ``hello`` result."""

    engine: dict[str, Any]
    game: dict[str, Any]
    save_schema_version: str = ""
    capabilities: dict[str, bool] = Field(default_factory=dict)
    profile: GameProfile
    protocol_version: int = PROTOCOL_VERSION

    @property
    def game_id(self) -> str:
        return str(self.game.get("id", ""))

    @property
    def game_version(self) -> str:
        return str(self.game.get("version", ""))

    def supports(self, capability: str) -> bool:
        return bool(self.capabilities.get(capability, False))


def validate_hello_result(data: Any) -> HelloResult:
    if not isinstance(data, dict):
        raise ProtocolError("hello result must be an object")
    try:
        return HelloResult.model_validate(data)
    except Exception as exc:
        raise ProtocolError(f"invalid hello result: {exc}") from exc


def validate_observation_result(data: Any) -> dict[str, Any]:
    """Validate an observe_state / execute_action observation payload."""
    if not isinstance(data, dict):
        raise ProtocolError("observation result must be an object")
    if "observations" not in data or not isinstance(data["observations"], dict):
        raise ProtocolError("observation result missing 'observations' object")
    return data


def validate_action_list(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, dict) or not isinstance(data.get("actions"), list):
        raise ProtocolError("enumerate_actions result must contain an 'actions' array")
    actions = []
    for item in data["actions"]:
        if not isinstance(item, dict) or "action_id" not in item:
            raise ProtocolError("each action must be an object with 'action_id'")
        actions.append(item)
    return actions