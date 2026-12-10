"""Pattern matching with capture variables — the foundation of
``pattern_preservation`` contract rules.

A pattern is a JSON structure in which:

* a dict **key** of the form ``$name`` captures each key of the matched dict
  (e.g. ``{"quests": {"$quest_id": ...}}`` captures every quest id). A
  key-capture pattern must not mix with literal or ``$any`` keys at the same
  level (rejected at contract validation);
* a dict **value** of the form ``$name`` captures the matched value;
  ``$any`` matches any value without capturing;
* a dict key of the form ``$any`` is an existential quantifier over the
  object's values: the sub-pattern must match at least one value;
* any other value is a literal and must compare equal after canonicalisation
  (so ``1`` matches ``1.0`` and key order never matters);
* lists match element-wise (same length, same order).

Object patterns and list patterns are **conjunctions**: every part must match,
and bindings combine across parts (a capture used in two places must bind
consistently). Matching is pure and deterministic; it never executes code.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..core.canonical import canonicalize, strict_equal


@dataclass
class MatchResult:
    matched: bool
    bindings: list[dict[str, Any]] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)


def _is_capture(token: Any) -> bool:
    return isinstance(token, str) and token.startswith("$") and token != "$$"


def _capture_name(token: str) -> str:
    return token[1:]


def _literal_equal(a: Any, b: Any) -> bool:
    """Compare two literals after canonicalisation (order/precision safe).

    Type-aware: bool literals never match ints (``true`` != ``1``).
    """
    try:
        return strict_equal(canonicalize(a), canonicalize(b))
    except (TypeError, ValueError):
        return a == b


def collect_bindings(
    pattern: Any,
    document: Any,
    fixed: dict[str, Any] | None = None,
    path: str = "",
) -> list[dict[str, Any]]:
    """Return every binding set under which ``pattern`` matches ``document``.

    ``fixed`` pre-constrains capture variables (used when checking the ``then``
    side of a preservation rule against bindings found on the baseline side).
    """
    fixed = fixed or {}
    results: list[dict[str, Any]] = []
    _collect(pattern, document, fixed, path, results, [])
    return results


def _fail(failures: list[str], path: str, message: str) -> None:
    failures.append(f"{path or '$'}: {message}")


def _collect_sub(
    pattern: Any, document: Any, fixed: dict[str, Any], path: str
) -> tuple[list[dict[str, Any]], list[str]]:
    """Collect bindings for one sub-pattern, returning (bindings, failures)."""
    results: list[dict[str, Any]] = []
    failures: list[str] = []
    _collect(pattern, document, fixed, path, results, failures)
    return results, failures


def _collect(
    pattern: Any,
    document: Any,
    fixed: dict[str, Any],
    path: str,
    results: list[dict[str, Any]],
    failures: list[str],
) -> None:
    # --- value capture: bind or check consistency -------------------------
    if _is_capture(pattern):
        name = _capture_name(pattern)
        if name == "any":
            results.append(dict(fixed))
            return
        if name in fixed:
            if _literal_equal(fixed[name], document):
                results.append(dict(fixed))
            else:
                _fail(
                    failures,
                    path,
                    f"capture ${name} inconsistent: bound={fixed[name]!r} vs {document!r}",
                )
            return
        new = dict(fixed)
        new[name] = document
        results.append(new)
        return

    # --- objects -----------------------------------------------------------
    if isinstance(pattern, dict):
        if not isinstance(document, dict):
            _fail(failures, path, f"expected object, got {type(document).__name__}")
            return
        keys = list(pattern.keys())
        key_captures = [k for k in keys if _is_capture(k) and _capture_name(k) != "any"]
        has_any_key = "$any" in pattern
        literal_keys = [k for k in keys if not _is_capture(k)]

        if key_captures:
            if len(key_captures) != 1 or literal_keys or has_any_key:
                _fail(
                    failures,
                    path,
                    "key-capture pattern must not mix with literal or '$any' keys",
                )
                return
            cap = _capture_name(key_captures[0])
            sub_pattern = pattern[key_captures[0]]
            for key in document:
                child_path = f"{path}.{key}" if path else str(key)
                new_fixed = dict(fixed)
                if cap in new_fixed:
                    if not _literal_equal(new_fixed[cap], key):
                        _fail(failures, child_path, f"key capture ${cap} inconsistent")
                        continue
                else:
                    new_fixed[cap] = key
                _collect(sub_pattern, document[key], new_fixed, child_path, results, failures)
            return

        if has_any_key:
            if literal_keys or len(keys) != 1:
                _fail(failures, path, "'$any' key pattern must be the only key at this level")
                return
            any_pattern = pattern["$any"]
            seen_keys: set[str] = set()
            for key, value in document.items():
                child_path = f"{path}.{key}" if path else str(key)
                sub_results, _ = _collect_sub(any_pattern, value, fixed, child_path)
                for binding in sub_results:
                    fingerprint = _binding_fingerprint(binding)
                    if fingerprint not in seen_keys:
                        seen_keys.add(fingerprint)
                        results.append(binding)
            if not results:
                _fail(failures, path, "no document value matches the '$any' key pattern")
            return

        # All-literal keys: conjunction with binding accumulation.
        accumulated: list[dict[str, Any]] = [dict(fixed)]
        for key, sub_pattern in pattern.items():
            child_path = f"{path}.{key}" if path else str(key)
            if key not in document:
                _fail(failures, child_path, "key missing in document")
                accumulated = []
                break
            next_results: list[dict[str, Any]] = []
            first_failure: str | None = None
            for binding in accumulated:
                sub_results, sub_failures = _collect_sub(
                    sub_pattern, document[key], binding, child_path
                )
                next_results.extend(sub_results)
                if sub_failures and first_failure is None:
                    first_failure = sub_failures[0]
            accumulated = next_results
            if not accumulated:
                if first_failure:
                    _fail(failures, child_path, first_failure)
                break
        results.extend(accumulated)
        return

    # --- arrays: conjunction over elements ---------------------------------
    if isinstance(pattern, list):
        if not isinstance(document, list):
            _fail(failures, path, f"expected array, got {type(document).__name__}")
            return
        if len(pattern) != len(document):
            _fail(
                failures,
                path,
                f"array length {len(document)} != pattern length {len(pattern)}",
            )
            return
        accumulated = [dict(fixed)]
        for i, (p_item, d_item) in enumerate(zip(pattern, document)):
            child_path = f"{path}.{i}"
            next_results: list[dict[str, Any]] = []
            first_failure: str | None = None
            for binding in accumulated:
                sub_results, sub_failures = _collect_sub(p_item, d_item, binding, child_path)
                next_results.extend(sub_results)
                if sub_failures and first_failure is None:
                    first_failure = sub_failures[0]
            accumulated = next_results
            if not accumulated:
                _fail(failures, child_path, first_failure or f"element {i} did not match")
                break
        results.extend(accumulated)
        return

    # --- literal value ------------------------------------------------------
    if _literal_equal(pattern, document):
        results.append(dict(fixed))
    else:
        _fail(failures, path, f"literal mismatch: pattern={pattern!r} document={document!r}")


def _binding_fingerprint(binding: dict[str, Any]) -> str:
    import json

    return json.dumps(binding, sort_keys=True, default=repr)


def match_pattern(pattern: Any, document: Any, fixed: dict[str, Any] | None = None) -> MatchResult:
    """Convenience wrapper returning a MatchResult with failure reasons."""
    failures: list[str] = []
    results: list[dict[str, Any]] = []
    _collect(pattern, document, fixed or {}, "", results, failures)
    return MatchResult(matched=bool(results), bindings=results, failures=failures)


def validate_pattern_keys(pattern: Any, path: str = "") -> list[str]:
    """Static validation of pattern structure; returns problem descriptions."""
    problems: list[str] = []
    if isinstance(pattern, dict):
        keys = list(pattern.keys())
        key_captures = [k for k in keys if _is_capture(k) and _capture_name(k) != "any"]
        literal_keys = [k for k in keys if not _is_capture(k)]
        if key_captures and (len(key_captures) != 1 or literal_keys or "$any" in pattern):
            problems.append(
                f"{path or '$'}: key-capture pattern must not mix with literal or '$any' keys"
            )
        if "$any" in pattern and (literal_keys or len(keys) != 1):
            problems.append(f"{path or '$'}: '$any' key pattern must be the only key at this level")
        for key, sub in pattern.items():
            problems.extend(validate_pattern_keys(sub, f"{path}.{key}" if path else str(key)))
    elif isinstance(pattern, list):
        for i, item in enumerate(pattern):
            problems.extend(validate_pattern_keys(item, f"{path}.{i}"))
    return problems