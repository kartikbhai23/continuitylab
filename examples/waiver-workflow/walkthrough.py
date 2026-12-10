"""Runnable walkthrough of the ContinuityLab waiver approval workflow.

Demonstrates the full loop:
1. Detect regression (gate fails with ``violations``).
2. Record an approved waiver with justification.
3. Re-evaluate the gate (passes with ``waived_only``).
4. Print a report showing the ``waived`` status and ``waiver_id``.
"""

from __future__ import annotations

import json
from pathlib import Path

from continuitylab.contracts.evaluation import EvaluationContext, evaluate_contract
from continuitylab.contracts.schema import load_contract_file

HERE = Path(__file__).resolve().parent

BASELINE_STATE = {
    "abilities": {"unlocked": ["override", "scan"]},
}

CANDIDATE_STATE = {
    "abilities": {"unlocked": ["override", "pulse_radar"]},
}

CTX = EvaluationContext(
    baseline_version_id="game-1.0",
    candidate_version_id="game-1.1",
)


def _load_contract(filename: str):
    data = json.loads((HERE / filename).read_text(encoding="utf-8"))
    return load_contract_file(data)


def main() -> None:
    # Step 1: Detect regression without a waiver
    unwaived = _load_contract("contract_unwaived.json")
    result_before = evaluate_contract(unwaived, BASELINE_STATE, CANDIDATE_STATE, CTX)
    print(f"[1] Before waiver: overall={result_before.overall}")
    for v in result_before.verdicts:
        print(f"    rule={v.rule_id} status={v.status}")
    assert result_before.overall == "violations"

    # Step 2 & 3: Evaluate with the approved waiver recorded
    waived = _load_contract("contract_waived.json")
    result_after = evaluate_contract(waived, BASELINE_STATE, CANDIDATE_STATE, CTX)
    print(f"[2] After waiver:  overall={result_after.overall}")
    for v in result_after.verdicts:
        print(f"    rule={v.rule_id} status={v.status} waiver_id={v.waiver_id}")
    assert result_after.overall == "waived_only"
    assert result_after.verdicts[0].status == "waived"
    assert result_after.verdicts[0].waiver_id == "w-scan-deprecated-1.1"
    print("[3] Gate passed with waiver.")


if __name__ == "__main__":
    main()
