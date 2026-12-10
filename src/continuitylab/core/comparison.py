"""Observation comparison: diff trees and first-divergence detection.

Comparison operates on *canonicalised* observations. The diff tree marks
added / removed / changed nodes with stable concrete paths. First divergence
is the earliest action step at which the two versions' canonical state hashes
differ (or a contract rule first fires — supplied by the caller).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

from .canonical import canonicalize, state_hash
from .paths import format_value


@dataclass(frozen=True)
class DiffNode:
    path: str
    kind: str  # "added" | "removed" | "changed" | "same"
    baseline_value: Any = None
    candidate_value: Any = None

    @property
    def is_change(self) -> bool:
        return self.kind in ("added", "removed", "changed")


@dataclass
class ComparisonResult:
    identical: bool
    baseline_hash: str
    candidate_hash: str
    nodes: list[DiffNode] = field(default_factory=list)

    @property
    def changes(self) -> list[DiffNode]:
        return [n for n in self.nodes if n.is_change]

    def summary(self, limit: int = 20) -> str:
        if self.identical:
            return "observations identical"
        lines = [f"{len(self.changes)} difference(s):"]
        for node in self.changes[:limit]:
            if node.kind == "added":
                lines.append(f"  + {node.path} = {format_value(node.candidate_value)}")
            elif node.kind == "removed":
                lines.append(f"  - {node.path} = {format_value(node.baseline_value)}")
            else:
                lines.append(
                    f"  ~ {node.path}: {format_value(node.baseline_value)}"
                    f" -> {format_value(node.candidate_value)}"
                )
        if len(self.changes) > limit:
            lines.append(f"  ... and {len(self.changes) - limit} more")
        return "\n".join(lines)


def diff_observations(
    baseline: Any,
    candidate: Any,
    *,
    set_paths: Iterable[str] = (),
) -> ComparisonResult:
    """Structurally diff two observation documents after canonicalisation."""
    b = canonicalize(baseline, set_paths=set_paths)
    c = canonicalize(candidate, set_paths=set_paths)
    bh = state_hash(baseline, set_paths=set_paths)
    ch = state_hash(candidate, set_paths=set_paths)
    nodes: list[DiffNode] = []
    _diff(b, c, "", nodes)
    return ComparisonResult(identical=(bh == ch), baseline_hash=bh, candidate_hash=ch, nodes=nodes)


def _diff(b: Any, c: Any, path: str, nodes: list[DiffNode]) -> None:
    if isinstance(b, dict) and isinstance(c, dict):
        for key in sorted(set(b) | set(c)):
            child = f"{path}.{key}" if path else str(key)
            if key not in b:
                nodes.append(DiffNode(child, "added", candidate_value=c[key]))
            elif key not in c:
                nodes.append(DiffNode(child, "removed", baseline_value=b[key]))
            else:
                _diff(b[key], c[key], child, nodes)
        return
    if isinstance(b, list) and isinstance(c, list):
        for i in range(max(len(b), len(c))):
            child = f"{path}.{i}" if path else str(i)
            if i >= len(b):
                nodes.append(DiffNode(child, "added", candidate_value=c[i]))
            elif i >= len(c):
                nodes.append(DiffNode(child, "removed", baseline_value=b[i]))
            else:
                _diff(b[i], c[i], child, nodes)
        return
    if b != c:
        nodes.append(DiffNode(path or "$", "changed", baseline_value=b, candidate_value=c))


@dataclass(frozen=True)
class DivergencePoint:
    """The first meaningful divergence between two version runs."""

    step_index: int
    action_id: str
    baseline_state_hash: str
    candidate_state_hash: str
    reason: str  # "state_hash" | "contract" | "execution_error"
    detail: str = ""


def find_first_divergence(
    steps: Iterable[dict[str, Any]],
    *,
    contract_fired_at: dict[int, str] | None = None,
) -> DivergencePoint | None:
    """Find the first step where versions diverge.

    ``steps`` is a sequence of dicts with keys: ``index``, ``action_id``,
    ``baseline_state_hash``, ``candidate_state_hash``, and optionally
    ``baseline_error`` / ``candidate_error``.
    ``contract_fired_at`` maps step index -> human-readable reason for steps
    at which a contract rule first fired.
    """
    contract_fired_at = contract_fired_at or {}
    for step in steps:
        idx = step["index"]
        if idx in contract_fired_at:
            return DivergencePoint(
                step_index=idx,
                action_id=step.get("action_id", ""),
                baseline_state_hash=step.get("baseline_state_hash", ""),
                candidate_state_hash=step.get("candidate_state_hash", ""),
                reason="contract",
                detail=contract_fired_at[idx],
            )
        b_err = step.get("baseline_error")
        c_err = step.get("candidate_error")
        if b_err or c_err:
            if b_err and c_err and b_err == c_err:
                # Identical failure on both sides: consistent behaviour,
                # not a divergence. Continue to the next step.
                continue
            side = "baseline" if b_err else "candidate"
            err = b_err or c_err or ""
            return DivergencePoint(
                step_index=idx,
                action_id=step.get("action_id", ""),
                baseline_state_hash=step.get("baseline_state_hash", ""),
                candidate_state_hash=step.get("candidate_state_hash", ""),
                reason="execution_error",
                detail=f"{side} execution error: {err}",
            )
        if step["baseline_state_hash"] != step["candidate_state_hash"]:
            return DivergencePoint(
                step_index=idx,
                action_id=step.get("action_id", ""),
                baseline_state_hash=step["baseline_state_hash"],
                candidate_state_hash=step["candidate_state_hash"],
                reason="state_hash",
                detail="canonical state hashes differ after action",
            )
    return None