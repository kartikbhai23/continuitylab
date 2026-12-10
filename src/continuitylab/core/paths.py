"""Dotted path resolution with wildcard support, shared by comparison and
contract evaluation.

Path syntax: ``a.b.c`` where each segment indexes a dict key or list index.
``*`` matches every key of a dict or every index of a list. ``**`` is not
supported (kept deliberately simple). Resolution returns *all* matches as a
list of ``(concrete_path, value)`` pairs; an empty list means "no match".
"""
from __future__ import annotations

from typing import Any

from .errors import ValidationError


def parse_path(path: str) -> list[str]:
    if not isinstance(path, str) or not path.strip():
        raise ValidationError(f"invalid observation path: {path!r}")
    parts = path.split(".")
    for part in parts:
        if not part:
            raise ValidationError(f"invalid observation path (empty segment): {path!r}")
    return parts


def resolve_path(document: Any, path: str) -> list[tuple[str, Any]]:
    """Resolve a dotted path (with ``*`` wildcards) against a document.

    Returns a list of ``(concrete_path, value)`` for every match.
    """
    parts = parse_path(path)
    results: list[tuple[str, Any]] = []
    _resolve(document, parts, "", results)
    return results


def _resolve(node: Any, parts: list[str], prefix: str, results: list[tuple[str, Any]]) -> None:
    if not parts:
        results.append((prefix or "$", node))
        return
    seg, rest = parts[0], parts[1:]
    if seg == "*":
        if isinstance(node, dict):
            for key in node:
                _resolve(node[key], rest, _join(prefix, str(key)), results)
        elif isinstance(node, list):
            for i, item in enumerate(node):
                _resolve(item, rest, _join(prefix, str(i)), results)
        # any other type: wildcard matches nothing
        return
    if isinstance(node, dict):
        if seg in node:
            _resolve(node[seg], rest, _join(prefix, seg), results)
        return
    if isinstance(node, list):
        try:
            idx = int(seg)
        except ValueError:
            return
        if 0 <= idx < len(node):
            _resolve(node[idx], rest, _join(prefix, str(idx)), results)
        return
    # scalar: no further resolution


def _join(prefix: str, segment: str) -> str:
    return f"{prefix}.{segment}" if prefix else segment


def get_path(document: Any, path: str) -> Any:
    """Resolve a path without wildcards; raise ValidationError if absent."""
    if "*" in path:
        raise ValidationError(f"get_path requires a concrete path, got wildcard: {path!r}")
    matches = resolve_path(document, path)
    if not matches:
        raise ValidationError(f"path not found: {path!r}")
    return matches[0][1]


def path_matches_pattern(path: str, pattern: str) -> bool:
    """True if a concrete dotted path matches a pattern with ``*`` segments."""
    path_parts = path.split(".")
    pattern_parts = pattern.split(".")
    if len(path_parts) != len(pattern_parts):
        return False
    return all(p == "*" or p == seg for p, seg in zip(pattern_parts, path_parts))


def format_value(value: Any, limit: int = 200) -> str:
    """Compact human-readable rendering for reports."""
    import json

    try:
        text = json.dumps(value, sort_keys=True, ensure_ascii=False)
    except (TypeError, ValueError):
        text = repr(value)
    if len(text) > limit:
        return text[: limit - 3] + "..."
    return text