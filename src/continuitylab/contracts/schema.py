"""Behavioural compatibility contract schema (``cl-contract/1``).

Contracts are declarative JSON files. They never contain executable code: every
rule is one of four closed kinds evaluated by the first-party evaluator in
:mod:`continuitylab.contracts.evaluation` (see ADR-0003).
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from ..core.errors import ContractError
from ..core.models import StrictModel

SCHEMA_CONTRACT = "cl-contract/1"

Severity = Literal["regression", "warning", "info"]


class RuleBase(StrictModel):
    rule_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    description: str = ""
    severity: Severity = "regression"
    rationale: str = ""


class PatternPreservationRule(RuleBase):
    """A structural pattern matched on baseline observations must also match
    on candidate observations, for every capture binding found on the baseline
    side."""

    kind: Literal["pattern_preservation"]
    when: dict[str, Any] = Field(description="pattern matched against baseline observations")
    then: dict[str, Any] = Field(description="pattern matched against candidate observations")

    @model_validator(mode="after")
    def _check_patterns(self) -> "PatternPreservationRule":
        from .predicates import validate_pattern_keys

        problems = validate_pattern_keys(self.when, "when") + validate_pattern_keys(self.then, "then")
        if problems:
            raise ContractError("; ".join(problems))
        return self


class ValueCompareRule(RuleBase):
    """Compare a value from the baseline document with one from the candidate
    document (cross form), or a value against a literal (literal form)."""

    kind: Literal["value_compare"]
    op: Literal["eq", "ne", "lt", "lte", "gt", "gte", "exists", "missing"]
    # cross form
    baseline_path: str | None = None
    candidate_path: str | None = None
    # literal form
    side: Literal["baseline", "candidate"] | None = None
    path: str | None = None
    value: Any = None

    @model_validator(mode="after")
    def _check_forms(self) -> "ValueCompareRule":
        cross = self.baseline_path is not None and self.candidate_path is not None
        literal = self.side is not None and self.path is not None
        if cross and literal:
            raise ContractError("value_compare rule cannot mix cross and literal forms")
        if not cross and not literal:
            raise ContractError("value_compare rule requires cross or literal form")
        if cross and self.op in ("exists", "missing"):
            raise ContractError("exists/missing ops require the literal form")
        if literal and self.op in ("eq", "ne", "lt", "lte", "gt", "gte") and self.value is None:
            raise ContractError("comparison ops in literal form require 'value'")
        if literal and self.op in ("exists", "missing") and self.value is not None:
            raise ContractError("exists/missing ops must not set 'value'")
        for p in (self.baseline_path, self.candidate_path, self.path):
            if p is not None and "*" in p:
                raise ContractError(
                    "value_compare rules require concrete paths (no '*'); "
                    "use numeric_delta with wildcards for per-item checks"
                )
        return self


class SetCompareRule(RuleBase):
    """Compare two list-valued observation paths as unordered sets.

    Paths must be concrete (no wildcards); use ``numeric_delta`` for
    wildcard-paired per-item checks.
    """

    kind: Literal["set_compare"]
    set_op: Literal["superset", "subset", "equal", "disjoint"]
    baseline_path: str
    candidate_path: str

    @model_validator(mode="after")
    def _check_paths(self) -> "SetCompareRule":
        for p in (self.baseline_path, self.candidate_path):
            if "*" in p:
                raise ContractError("set_compare rules require concrete paths (no '*')")
        return self


class NumericDeltaRule(RuleBase):
    """candidate - baseline must be within tolerance for paired numeric paths.

    When both paths contain ``*`` wildcards, matches are paired by their
    wildcard skeleton so e.g. ``inventory.items.*.count`` preserves every
    item quantity individually.
    """

    kind: Literal["numeric_delta"]
    baseline_path: str
    candidate_path: str
    tolerance: float = Field(default=0.0, ge=0.0)
    exclude_skeletons: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_exclude(self) -> "NumericDeltaRule":
        # Exclude skeletons may be concrete paths or contain '*'.
        return self


Rule = (
    PatternPreservationRule
    | ValueCompareRule
    | SetCompareRule
    | NumericDeltaRule
)


class WaiverScope(StrictModel):
    version_pairs: list[tuple[str, str]] | None = None
    """(baseline_version_id, candidate_version_id) pairs this waiver applies to."""
    fixture_tags: list[str] | None = None
    """Fixture must carry at least one of these tags for the waiver to apply."""


class Waiver(StrictModel):
    """Explicit approval of an intentional behaviour change for one rule."""

    waiver_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    rule_id: str
    justification: str = Field(min_length=10)
    approved_by: str = Field(min_length=1)
    date: str = Field(description="ISO date of approval")
    expires: str | None = Field(default=None, description="ISO date; null = never")
    scope: WaiverScope | None = None

    @field_validator("date", "expires")
    @classmethod
    def _iso_dates(cls, value: str | None) -> str | None:
        if value is None:
            return None
        # Reject malformed dates at the schema boundary so waiver expiry can
        # never silently misbehave in the evaluator.
        date.fromisoformat(value)
        return value


class ContractFile(StrictModel):
    schema_: Literal[SCHEMA_CONTRACT] = Field(alias="schema")
    contract_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    title: str = ""
    description: str = ""
    rules: list[Rule] = Field(min_length=1)
    waivers: list[Waiver] = Field(default_factory=list)

    model_config = {"extra": "forbid", "populate_by_name": True}

    @model_validator(mode="after")
    def _check_references(self) -> "ContractFile":
        seen: set[str] = set()
        for rule in self.rules:
            if rule.rule_id in seen:
                raise ContractError(f"duplicate rule_id: {rule.rule_id}")
            seen.add(rule.rule_id)
        for waiver in self.waivers:
            if waiver.rule_id not in seen:
                raise ContractError(
                    f"waiver {waiver.waiver_id} references unknown rule_id {waiver.rule_id}"
                )
        return self


def load_contract_file(data: Any) -> ContractFile:
    """Validate raw data as a contract file with helpful errors."""
    try:
        return ContractFile.model_validate(data)
    except Exception as exc:  # pydantic ValidationError and our ContractError
        raise ContractError(f"invalid contract file: {exc}") from exc


def resolve_contract_ref(contracts_dir: Path, ref: str) -> Path:
    """Resolve a scenario contract reference inside the project contracts dir.

    Scenario files are untrusted input: absolute paths, parent traversal and
    null bytes are rejected so contract references cannot escape project
    containment (SECURITY.md §2.1). Symlink escapes are rejected by resolving
    both sides before comparison.
    """
    if "\x00" in ref:
        raise ContractError(f"contract reference contains a null byte: {ref!r}")
    rel = Path(ref)
    if rel.is_absolute():
        raise ContractError(
            f"contract reference must be relative to the contracts directory: {ref!r}"
        )
    if any(part == ".." for part in rel.parts):
        raise ContractError(
            f"contract reference must not traverse parent directories: {ref!r}"
        )
    base = contracts_dir.resolve()
    target = (contracts_dir / rel).resolve()
    if target != base and base not in target.parents:
        raise ContractError(
            f"contract reference escapes the contracts directory: {ref!r}"
        )
    return contracts_dir / rel