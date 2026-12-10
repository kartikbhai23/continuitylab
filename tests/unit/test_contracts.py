"""Unit tests for contract schema validation and rule evaluation."""
import pytest

from continuitylab.contracts.evaluation import EvaluationContext, evaluate_contract
from continuitylab.contracts.schema import load_contract_file
from continuitylab.core.errors import ContractError

CTX = EvaluationContext(baseline_version_id="g-1.0", candidate_version_id="g-1.1")


def make_contract(rules, waivers=None):
    return load_contract_file({
        "schema": "cl-contract/1",
        "contract_id": "test-contract",
        "title": "Test",
        "rules": rules,
        "waivers": waivers or [],
    })


BASELINE = {
    "quests": {"q_reactor": {"status": "completed", "stage": 3},
               "q_comms": {"status": "active"}},
    "abilities": {"unlocked": ["override", "scan"]},
    "inventory": {"items": {"scrap": {"count": 12}, "coil": {"count": 3}}},
    "world": {"regions": {"lab": {"accessible": True}, "dock": {"accessible": True}}},
    "energy": {"current": 40, "max": 100},
}


def test_pattern_preservation_pass():
    contract = make_contract([{
        "kind": "pattern_preservation",
        "rule_id": "completed-stays-completed",
        "when": {"quests": {"$qid": {"status": "completed"}}},
        "then": {"quests": {"$qid": {"status": "completed"}}},
    }])
    candidate = dict(BASELINE)
    result = evaluate_contract(contract, BASELINE, candidate, CTX)
    assert result.overall == "pass"
    assert result.verdicts[0].status == "pass"


def test_pattern_preservation_violation():
    contract = make_contract([{
        "kind": "pattern_preservation",
        "rule_id": "completed-stays-completed",
        "when": {"quests": {"$qid": {"status": "completed"}}},
        "then": {"quests": {"$qid": {"status": "completed"}}},
    }])
    candidate = {**BASELINE, "quests": {"q_reactor": {"status": "active", "stage": 1},
                                        "q_comms": {"status": "active"}}}
    result = evaluate_contract(contract, BASELINE, candidate, CTX)
    assert result.overall == "violations"
    v = result.verdicts[0]
    assert v.status == "violated"
    assert v.binding == {"qid": "q_reactor"}
    assert v.details


def test_pattern_preservation_vacuous():
    contract = make_contract([{
        "kind": "pattern_preservation",
        "rule_id": "r",
        "when": {"quests": {"$qid": {"status": "nonexistent"}}},
        "then": {"quests": {"$qid": {"status": "nonexistent"}}},
    }])
    result = evaluate_contract(contract, BASELINE, BASELINE, CTX)
    assert result.verdicts[0].status == "not_applicable"
    assert result.overall == "pass"


def test_set_compare_superset():
    contract = make_contract([{
        "kind": "set_compare",
        "rule_id": "abilities-never-lost",
        "set_op": "superset",
        "baseline_path": "abilities.unlocked",
        "candidate_path": "abilities.unlocked",
    }])
    # candidate keeps both and adds one: OK
    cand = {**BASELINE, "abilities": {"unlocked": ["override", "scan", "new"]}}
    assert evaluate_contract(contract, BASELINE, cand, CTX).overall == "pass"
    # candidate lost one: violation
    cand2 = {**BASELINE, "abilities": {"unlocked": ["override"]}}
    result = evaluate_contract(contract, BASELINE, cand2, CTX)
    assert result.overall == "violations"
    assert "scan" in result.verdicts[0].details[0]


def test_numeric_delta_wildcard_pairing():
    contract = make_contract([{
        "kind": "numeric_delta",
        "rule_id": "inventory-preserved",
        "baseline_path": "inventory.items.*.count",
        "candidate_path": "inventory.items.*.count",
        "tolerance": 0,
    }])
    cand = {**BASELINE, "inventory": {"items": {"scrap": {"count": 12}, "coil": {"count": 2}}}}
    result = evaluate_contract(contract, BASELINE, cand, CTX)
    assert result.overall == "violations"
    assert any("coil" in d for d in result.verdicts[0].details)
    # identical: pass
    assert evaluate_contract(contract, BASELINE, BASELINE, CTX).overall == "pass"


def test_numeric_delta_exclusion():
    contract = make_contract([{
        "kind": "numeric_delta",
        "rule_id": "inventory-preserved",
        "baseline_path": "inventory.items.*.count",
        "candidate_path": "inventory.items.*.count",
        "tolerance": 0,
        "exclude_skeletons": ["inventory.items.coil.count"],
    }])
    cand = {**BASELINE, "inventory": {"items": {"scrap": {"count": 12}, "coil": {"count": 99}}}}
    assert evaluate_contract(contract, BASELINE, cand, CTX).overall == "pass"


def test_numeric_delta_missing_path_violation():
    contract = make_contract([{
        "kind": "numeric_delta",
        "rule_id": "r",
        "baseline_path": "inventory.items.*.count",
        "candidate_path": "inventory.items.*.count",
    }])
    cand = {**BASELINE, "inventory": {"items": {"scrap": {"count": 12}}}}  # coil gone
    result = evaluate_contract(contract, BASELINE, cand, CTX)
    assert result.overall == "violations"
    assert any("coil" in d for d in result.verdicts[0].details)


def test_value_compare_cross():
    contract = make_contract([{
        "kind": "value_compare",
        "rule_id": "energy-max-unchanged",
        "op": "eq",
        "baseline_path": "energy.max",
        "candidate_path": "energy.max",
    }])
    assert evaluate_contract(contract, BASELINE, BASELINE, CTX).overall == "pass"
    cand = {**BASELINE, "energy": {"current": 40, "max": 80}}
    result = evaluate_contract(contract, BASELINE, cand, CTX)
    assert result.overall == "violations"


def test_value_compare_literal_exists():
    contract = make_contract([{
        "kind": "value_compare",
        "rule_id": "lab-exists",
        "op": "exists",
        "side": "candidate",
        "path": "world.regions.lab",
    }])
    assert evaluate_contract(contract, BASELINE, BASELINE, CTX).overall == "pass"
    cand = {**BASELINE, "world": {"regions": {"dock": {"accessible": True}}}}
    assert evaluate_contract(contract, BASELINE, cand, CTX).overall == "violations"


def test_waiver_suppresses_violation():
    rules = [{
        "kind": "pattern_preservation",
        "rule_id": "completed-stays-completed",
        "when": {"quests": {"$qid": {"status": "completed"}}},
        "then": {"quests": {"$qid": {"status": "completed"}}},
    }]
    waivers = [{
        "waiver_id": "w-quest-rework",
        "rule_id": "completed-stays-completed",
        "justification": "Quest rework in 1.2 intentionally resets reactor quest stage.",
        "approved_by": "lead",
        "date": "2026-12-10",
    }]
    contract = make_contract(rules, waivers)
    candidate = {**BASELINE, "quests": {"q_reactor": {"status": "active", "stage": 1},
                                        "q_comms": {"status": "active"}}}
    result = evaluate_contract(contract, BASELINE, candidate, CTX)
    assert result.overall == "waived_only"
    assert result.verdicts[0].status == "waived"
    assert result.verdicts[0].waiver_id == "w-quest-rework"


def test_waiver_scope_version_pair():
    rules = [{
        "kind": "set_compare",
        "rule_id": "no-new-abilities",
        "set_op": "subset",
        "baseline_path": "abilities.unlocked",
        "candidate_path": "abilities.unlocked",
    }]
    waivers = [{
        "waiver_id": "w-new-ability-1.2",
        "rule_id": "no-new-abilities",
        "justification": "v1.2 intentionally adds emergency_shield ability.",
        "approved_by": "lead",
        "date": "2026-12-10",
        "scope": {"version_pairs": [["g-1.0", "g-1.2"]]},
    }]
    contract = make_contract(rules, waivers)
    cand = {**BASELINE, "abilities": {"unlocked": ["override", "scan", "emergency_shield"]}}
    # 1.0 -> 1.1: waiver does NOT apply (scope mismatch)
    ctx_11 = EvaluationContext(baseline_version_id="g-1.0", candidate_version_id="g-1.1")
    assert evaluate_contract(contract, BASELINE, cand, ctx_11).overall == "violations"
    # 1.0 -> 1.2: waiver applies
    ctx_12 = EvaluationContext(baseline_version_id="g-1.0", candidate_version_id="g-1.2")
    assert evaluate_contract(contract, BASELINE, cand, ctx_12).overall == "waived_only"


def test_waiver_expiry():
    rules = [{
        "kind": "value_compare",
        "rule_id": "r",
        "op": "eq",
        "baseline_path": "energy.max",
        "candidate_path": "energy.max",
    }]
    waivers = [{
        "waiver_id": "w-expired",
        "rule_id": "r",
        "justification": "Temporary waiver that has expired.",
        "approved_by": "lead",
        "date": "2026-01-01",
        "expires": "2026-06-01",
    }]
    contract = make_contract(rules, waivers)
    cand = {**BASELINE, "energy": {"current": 40, "max": 80}}
    ctx = EvaluationContext(baseline_version_id="g-1.0", candidate_version_id="g-1.1",
                            run_date="2026-12-10")
    result = evaluate_contract(contract, BASELINE, cand, ctx)
    assert result.overall == "violations"  # expired waiver does not apply


def test_invalid_contract_rejected():
    with pytest.raises(ContractError):
        make_contract([{"kind": "value_compare", "rule_id": "r", "op": "eq"}])  # no form
    with pytest.raises(ContractError):
        make_contract([{"kind": "pattern_preservation", "rule_id": "r",
                        "when": {"$a": {}}, "then": {"$a": {}, "b": 1}}])  # mixed keys
    with pytest.raises(ContractError):
        load_contract_file({"schema": "wrong/1", "contract_id": "x", "rules": []})
    with pytest.raises(ContractError):
        make_contract([{"kind": "set_compare", "rule_id": "r", "set_op": "superset",
                        "baseline_path": "a.*", "candidate_path": "a.*"}])


def test_duplicate_rule_ids_rejected():
    with pytest.raises(ContractError):
        make_contract([
            {"kind": "value_compare", "rule_id": "dup", "op": "exists",
             "side": "baseline", "path": "energy.max"},
            {"kind": "value_compare", "rule_id": "dup", "op": "exists",
             "side": "baseline", "path": "energy.current"},
        ])


def test_waiver_unknown_rule_rejected():
    with pytest.raises(ContractError):
        make_contract(
            [{"kind": "value_compare", "rule_id": "r", "op": "exists",
              "side": "baseline", "path": "energy.max"}],
            [{"waiver_id": "w", "rule_id": "nope", "justification": "long enough justification",
              "approved_by": "lead", "date": "2026-12-10"}],
        )