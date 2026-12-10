"""Closed rule evaluator for behavioural contracts (ADR-0003).

Evaluates a :class:`~continuitylab.contracts.schema.ContractFile` against a
pair of canonicalised observation documents (baseline, candidate) and applies
waivers for explicitly approved intentional changes. No code from contract
files is ever executed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ..core.canonical import canonicalize, strict_equal
from ..core.errors import ContractError
from ..core.paths import path_matches_pattern, resolve_path
from .predicates import collect_bindings, match_pattern
from .schema import (
    ContractFile,
    NumericDeltaRule,
    PatternPreservationRule,
    SetCompareRule,
    ValueCompareRule,
    Waiver,
)

PASS = "pass"
VIOLATED = "violated"
WAIVED = "waived"
NOT_APPLICABLE = "not_applicable"


@dataclass
class EvaluationContext:
    baseline_version_id: str
    candidate_version_id: str
    fixture_tags: list[str] = field(default_factory=list)
    run_date: str = ""  # ISO date; empty = today
    set_paths: tuple[str, ...] = ()  # declared set paths; canonicalised as unordered sets


@dataclass
class RuleVerdict:
    rule_id: str
    kind: str
    severity: str
    status: str  # pass | violated | waived | not_applicable
    details: list[str] = field(default_factory=list)
    binding: dict[str, Any] | None = None
    waiver_id: str | None = None

    @property
    def failed(self) -> bool:
        return self.status == VIOLATED


@dataclass
class ContractEvaluation:
    contract_id: str
    verdicts: list[RuleVerdict] = field(default_factory=list)

    @property
    def violations(self) -> list[RuleVerdict]:
        return [v for v in self.verdicts if v.status == VIOLATED]

    @property
    def regression_violations(self) -> list[RuleVerdict]:
        return [v for v in self.violations if v.severity == "regression"]

    @property
    def waived(self) -> list[RuleVerdict]:
        return [v for v in self.verdicts if v.status == WAIVED]

    @property
    def overall(self) -> str:
        if self.regression_violations:
            return "violations"
        if self.violations:
            return "pass_with_warnings"
        if self.waived:
            return "waived_only"
        return "pass"


def evaluate_contract(
    contract: ContractFile,
    baseline: Any,
    candidate: Any,
    context: EvaluationContext,
) -> ContractEvaluation:
    baseline_c = canonicalize(baseline, set_paths=context.set_paths)
    candidate_c = canonicalize(candidate, set_paths=context.set_paths)
    evaluation = ContractEvaluation(contract_id=contract.contract_id)
    for rule in contract.rules:
        verdict = _evaluate_rule(rule, baseline_c, candidate_c, context)
        if verdict.status == VIOLATED:
            waiver = _find_waiver(contract.waivers, rule.rule_id, context)
            if waiver:
                verdict.status = WAIVED
                verdict.waiver_id = waiver.waiver_id
                verdict.details.append(
                    f"waived by {waiver.waiver_id}: {waiver.justification} "
                    f"(approved by {waiver.approved_by} on {waiver.date})"
                )
        evaluation.verdicts.append(verdict)
    return evaluation


# ---------------------------------------------------------------------------
# Per-rule evaluation
# ---------------------------------------------------------------------------


def _evaluate_rule(
    rule: Any, baseline: Any, candidate: Any, context: EvaluationContext
) -> RuleVerdict:
    if isinstance(rule, PatternPreservationRule):
        return _eval_pattern_preservation(rule, baseline, candidate)
    if isinstance(rule, ValueCompareRule):
        return _eval_value_compare(rule, baseline, candidate)
    if isinstance(rule, SetCompareRule):
        return _eval_set_compare(rule, baseline, candidate)
    if isinstance(rule, NumericDeltaRule):
        return _eval_numeric_delta(rule, baseline, candidate)
    raise ContractError(f"unknown rule kind: {getattr(rule, 'kind', '?')}")


def _eval_pattern_preservation(
    rule: PatternPreservationRule, baseline: Any, candidate: Any
) -> RuleVerdict:
    verdict = RuleVerdict(rule.rule_id, rule.kind, rule.severity, PASS)
    when_bindings = collect_bindings(rule.when, baseline)
    if not when_bindings:
        verdict.status = NOT_APPLICABLE
        verdict.details.append("baseline pattern did not match; rule vacuously satisfied")
        return verdict
    for binding in when_bindings:
        result = match_pattern(rule.then, candidate, fixed=binding)
        if not result.matched:
            verdict.status = VIOLATED
            verdict.binding = binding
            verdict.details.extend(result.failures or ["then-pattern did not match candidate"])
            break  # one binding is enough to fail the rule
    if verdict.status == PASS:
        verdict.details.append(f"{len(when_bindings)} baseline binding(s) preserved")
    return verdict


def _eval_value_compare(
    rule: ValueCompareRule, baseline: Any, candidate: Any
) -> RuleVerdict:
    verdict = RuleVerdict(rule.rule_id, rule.kind, rule.severity, PASS)
    if rule.baseline_path is not None and rule.candidate_path is not None:
        b_matches = resolve_path(baseline, rule.baseline_path)
        c_matches = resolve_path(candidate, rule.candidate_path)
        if not b_matches:
            verdict.status = VIOLATED
            verdict.details.append(f"baseline path not found: {rule.baseline_path}")
            return verdict
        if not c_matches:
            verdict.status = VIOLATED
            verdict.details.append(f"candidate path not found: {rule.candidate_path}")
            return verdict
        b_val, c_val = b_matches[0][1], c_matches[0][1]
        ok, detail = _compare_values(rule.op, b_val, c_val)
        if not ok:
            verdict.status = VIOLATED
            verdict.details.append(detail)
        return verdict

    # literal form
    document = baseline if rule.side == "baseline" else candidate
    matches = resolve_path(document, rule.path or "")
    if rule.op == "exists":
        if not matches:
            verdict.status = VIOLATED
            verdict.details.append(f"expected path to exist: {rule.path}")
        return verdict
    if rule.op == "missing":
        if matches:
            verdict.status = VIOLATED
            verdict.details.append(f"expected path to be missing: {rule.path}")
        return verdict
    if not matches:
        verdict.status = VIOLATED
        verdict.details.append(f"path not found: {rule.path}")
        return verdict
    ok, detail = _compare_values(rule.op, matches[0][1], rule.value)
    if not ok:
        verdict.status = VIOLATED
        verdict.details.append(detail)
    return verdict


def _compare_values(op: str, left: Any, right: Any) -> tuple[bool, str]:
    lc, rc = canonicalize(left), canonicalize(right)
    if op == "eq":
        ok = strict_equal(lc, rc)
        return (ok, f"values differ: {lc!r} vs {rc!r}")
    if op == "ne":
        ok = not strict_equal(lc, rc)
        return (ok, f"values unexpectedly equal: {lc!r}")
    # ordered comparisons require numbers
    if not isinstance(lc, (int, float)) or isinstance(lc, bool):
        return False, f"left value is not numeric: {lc!r}"
    if not isinstance(rc, (int, float)) or isinstance(rc, bool):
        return False, f"right value is not numeric: {rc!r}"
    if op == "lt":
        return (lc < rc, f"{lc!r} not < {rc!r}")
    if op == "lte":
        return (lc <= rc, f"{lc!r} not <= {rc!r}")
    if op == "gt":
        return (lc > rc, f"{lc!r} not > {rc!r}")
    if op == "gte":
        return (lc >= rc, f"{lc!r} not >= {rc!r}")
    return False, f"unknown op {op!r}"


def _as_set(values: list[Any]) -> set[str]:
    import json

    return {json.dumps(canonicalize(v), sort_keys=True) for v in values}


def _eval_set_compare(rule: SetCompareRule, baseline: Any, candidate: Any) -> RuleVerdict:
    verdict = RuleVerdict(rule.rule_id, rule.kind, rule.severity, PASS)
    b_matches = resolve_path(baseline, rule.baseline_path)
    c_matches = resolve_path(candidate, rule.candidate_path)
    if not b_matches:
        verdict.status = VIOLATED
        verdict.details.append(f"baseline path not found: {rule.baseline_path}")
        return verdict
    if not c_matches:
        verdict.status = VIOLATED
        verdict.details.append(f"candidate path not found: {rule.candidate_path}")
        return verdict
    b_val, c_val = b_matches[0][1], c_matches[0][1]
    if not isinstance(b_val, list) or not isinstance(c_val, list):
        verdict.status = VIOLATED
        verdict.details.append("set_compare requires list values at both paths")
        return verdict
    b_set, c_set = _as_set(b_val), _as_set(c_val)
    import json

    def pretty(s: set[str]) -> list[str]:
        return sorted(json.loads(x) for x in s)

    if rule.set_op == "superset" and not b_set <= c_set:
        verdict.status = VIOLATED
        verdict.details.append(
            f"candidate set missing baseline elements: {pretty(b_set - c_set)}"
        )
    elif rule.set_op == "subset" and not c_set <= b_set:
        verdict.status = VIOLATED
        verdict.details.append(
            f"candidate set has unexpected new elements: {pretty(c_set - b_set)}"
        )
    elif rule.set_op == "equal" and b_set != c_set:
        verdict.status = VIOLATED
        verdict.details.append(
            f"sets differ; missing: {pretty(b_set - c_set)}, extra: {pretty(c_set - b_set)}"
        )
    elif rule.set_op == "disjoint" and (b_set & c_set):
        verdict.status = VIOLATED
        verdict.details.append(f"sets unexpectedly share elements: {pretty(b_set & c_set)}")
    return verdict


def _skeleton(path: str) -> list[str]:
    return path.split(".")


def _eval_numeric_delta(
    rule: NumericDeltaRule, baseline: Any, candidate: Any
) -> RuleVerdict:
    verdict = RuleVerdict(rule.rule_id, rule.kind, rule.severity, PASS)
    b_sk, c_sk = _skeleton(rule.baseline_path), _skeleton(rule.candidate_path)
    if len(b_sk) != len(c_sk):
        verdict.status = VIOLATED
        verdict.details.append(
            "baseline/candidate paths have different skeleton lengths "
            f"({rule.baseline_path!r} vs {rule.candidate_path!r})"
        )
        return verdict
    wildcard_positions = [i for i, seg in enumerate(b_sk) if seg == "*"]
    if len(wildcard_positions) != len([i for i, seg in enumerate(c_sk) if seg == "*"]):
        verdict.status = VIOLATED
        verdict.details.append("baseline/candidate paths have different wildcard structures")
        return verdict
    if wildcard_positions and any(
        b_sk[i] != c_sk[i] for i in range(len(b_sk)) if b_sk[i] != "*"
    ):
        verdict.status = VIOLATED
        verdict.details.append("baseline/candidate path skeletons differ outside wildcards")
        return verdict

    b_matches = resolve_path(baseline, rule.baseline_path)
    c_matches = resolve_path(candidate, rule.candidate_path)
    c_by_path = {p: v for p, v in c_matches}

    if not wildcard_positions:
        if not b_matches:
            verdict.status = VIOLATED
            verdict.details.append(f"baseline path not found: {rule.baseline_path}")
            return verdict
        if not c_matches:
            verdict.status = VIOLATED
            verdict.details.append(f"candidate path not found: {rule.candidate_path}")
            return verdict
        b_val, c_val = b_matches[0][1], c_matches[0][1]
        _check_delta(verdict, rule, b_val, c_val, rule.baseline_path)
        return verdict

    # wildcard pairing: pair by concrete path
    if not b_matches:
        verdict.status = NOT_APPLICABLE
        verdict.details.append("no baseline matches; rule vacuously satisfied")
        return verdict
    for path, b_val in b_matches:
        if any(path_matches_pattern(path, sk) for sk in rule.exclude_skeletons):
            continue
        if path not in c_by_path:
            verdict.status = VIOLATED
            verdict.details.append(f"candidate path missing for baseline match: {path}")
            continue
        _check_delta(verdict, rule, b_val, c_by_path[path], path)
        if verdict.status == VIOLATED:
            break
    return verdict


def _check_delta(
    verdict: RuleVerdict, rule: NumericDeltaRule, b_val: Any, c_val: Any, path: str
) -> None:
    if isinstance(b_val, bool) or not isinstance(b_val, (int, float)):
        verdict.status = VIOLATED
        verdict.details.append(f"baseline value at {path} is not numeric: {b_val!r}")
        return
    if isinstance(c_val, bool) or not isinstance(c_val, (int, float)):
        verdict.status = VIOLATED
        verdict.details.append(f"candidate value at {path} is not numeric: {c_val!r}")
        return
    delta = abs(c_val - b_val)
    if delta > rule.tolerance + 1e-12:
        verdict.status = VIOLATED
        verdict.details.append(
            f"{path}: baseline={b_val!r} candidate={c_val!r} "
            f"delta={delta} exceeds tolerance={rule.tolerance}"
        )


# ---------------------------------------------------------------------------
# Waivers
# ---------------------------------------------------------------------------


def _find_waiver(waivers: list[Waiver], rule_id: str, context: EvaluationContext) -> Waiver | None:
    today = context.run_date or date.today().isoformat()
    for waiver in waivers:
        if waiver.rule_id != rule_id:
            continue
        if waiver.expires:
            try:
                expires_at = date.fromisoformat(waiver.expires)
                run_at = date.fromisoformat(today)
            except ValueError:
                # Malformed expiry: refuse to apply the waiver rather than
                # comparing raw strings (a bad date must not expire silently
                # nor apply forever).
                continue
            if expires_at < run_at:
                continue
        if waiver.scope:
            scope = waiver.scope
            pair_ok = True
            if scope.version_pairs is not None:
                pair = (context.baseline_version_id, context.candidate_version_id)
                pair_ok = pair in [tuple(p) for p in scope.version_pairs]
            tags_ok = True
            if scope.fixture_tags is not None:
                tags_ok = bool(set(scope.fixture_tags) & set(context.fixture_tags))
            if not (pair_ok and tags_ok):
                continue
        return waiver
    return None