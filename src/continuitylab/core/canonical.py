"""Canonicalisation of gameplay observations.

Observations emitted by game adapters are normalised here before hashing,
comparison or contract evaluation so that:

* the same logical state always produces the same canonical form and hash;
* dictionary key order never affects results;
* floating-point noise is reduced to a fixed precision;
* list-valued *sets* (declared by the game profile) are order-independent.

Canonicalisation is pure and deterministic. It never mutates its input.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Iterable

# Floating point values are rounded to this many decimal places during
# canonicalisation. Contract numeric rules should still use explicit
# tolerances; this only removes representation noise.
FLOAT_PRECISION = 9

# Hard cap on canonical JSON document size (defensive against pathological
# observations coming from adapters).
MAX_CANONICAL_BYTES = 32 * 1024 * 1024


def _canonical_number(value: float) -> float | int:
    """Normalise a float: integral values become ints, others are rounded."""
    if math.isnan(value) or math.isinf(value):
        raise ValueError("observation numbers must be finite")
    rounded = round(value, FLOAT_PRECISION)
    if rounded == int(rounded) and abs(rounded) < 1e15:
        return int(rounded)
    return rounded


def strict_equal(a: Any, b: Any) -> bool:
    """Type-aware equality: ``True`` is not ``1`` and ``False`` is not ``0``.

    Python's ``==`` equates bool with int; contract comparison must not, or a
    rule expecting ``true`` would pass on ``1`` (masking a regression).
    """
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    return a == b


def _canonical_value(value: Any, *, sort_sets: bool = False) -> Any:
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return _canonical_number(value)
    if isinstance(value, dict):
        out = {}
        for key in sorted(value.keys(), key=lambda k: str(k)):
            out[str(key)] = _canonical_value(value[key], sort_sets=sort_sets)
        return out
    if isinstance(value, (list, tuple)):
        items = [_canonical_value(v, sort_sets=sort_sets) for v in value]
        if sort_sets:
            items.sort(key=lambda v: json.dumps(v, sort_keys=True, ensure_ascii=True))
        return items
    raise TypeError(f"unsupported observation value type: {type(value).__name__}")


def canonicalize(value: Any, *, set_paths: Iterable[str] = ()) -> Any:
    """Return the canonical form of an observation document.

    ``set_paths`` are dotted path patterns (``*`` matches one level) whose
    list values are treated as unordered sets and sorted canonically.
    """
    set_patterns = tuple(set_paths)
    return _canonicalize_with_sets(value, (), set_patterns)


def _canonicalize_with_sets(value: Any, path: tuple[str, ...], patterns: tuple[str, ...]) -> Any:
    if isinstance(value, dict):
        out = {}
        for key in sorted(value.keys(), key=lambda k: str(k)):
            child_path = path + (str(key),)
            is_set = _path_matches(patterns, child_path)
            out[str(key)] = _canonicalize_with_sets(value[key], child_path, patterns)
            if is_set and isinstance(out[str(key)], list):
                out[str(key)] = sorted(
                    out[str(key)], key=lambda v: json.dumps(v, sort_keys=True, ensure_ascii=True)
                )
        return out
    if isinstance(value, list):
        return [_canonicalize_with_sets(v, path, patterns) for v in value]
    if isinstance(value, float):
        return _canonical_number(value)
    if value is None or isinstance(value, (bool, int, str)):
        return value
    raise TypeError(f"unsupported observation value type: {type(value).__name__}")


def _path_matches(patterns: tuple[str, ...], path: tuple[str, ...]) -> bool:
    """True if any pattern matches the path. Patterns are dotted strings."""
    for pattern in patterns:
        parts = pattern.split(".")
        if len(parts) != len(path):
            continue
        if all(p == "*" or p == seg for p, seg in zip(parts, path)):
            return True
    return False


def canonical_json(value: Any) -> str:
    """Deterministic JSON text for a canonicalised value."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    if len(text.encode("utf-8")) > MAX_CANONICAL_BYTES:
        raise ValueError("canonical observation exceeds size limit")
    return text


def state_hash(value: Any, *, set_paths: Iterable[str] = ()) -> str:
    """SHA-256 hash of the canonical form of ``value``."""
    canonical = canonicalize(value, set_paths=set_paths)
    return hashlib.sha256(canonical_json(canonical).encode("utf-8")).hexdigest()