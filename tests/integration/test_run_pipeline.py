"""Integration tests for the full run pipeline with the mock adapter.

These exercise: project setup, version registration, fixture import, scenario
execution on both versions, contract evaluation, waiver application, save/reload
checks, verdict computation, run persistence and fixture immutability after runs.
"""
import json
from pathlib import Path

import pytest

from continuitylab.adapters.base import MockAdapter
from continuitylab.config import Project
from continuitylab.contracts.schema import load_contract_file
from continuitylab.core.errors import SessionError
from continuitylab.core.models import ActionSpec, LaunchSpec, Scenario, VersionRef
from continuitylab.museum.fixtures import sha256_file
from continuitylab.services import ProjectServices

ACTIONS = [
    ActionSpec(action_id="collect_scrap"),
    ActionSpec(action_id="collect_scrap"),
    ActionSpec(action_id="craft_coil", params={"amount": 1}),
    ActionSpec(action_id="restore_power"),
]

CONTRACTS_DATA = [
    {
        "schema": "cl-contract/1",
        "contract_id": "abilities-never-lost",
        "title": "Unlocked abilities must never be lost",
        "rules": [
            {
                "kind": "set_compare",
                "rule_id": "abilities-superset",
                "set_op": "superset",
                "baseline_path": "abilities.unlocked",
                "candidate_path": "abilities.unlocked",
            }
        ],
        "waivers": [],
    },
    {
        "schema": "cl-contract/1",
        "contract_id": "quests-stable",
        "title": "Completed quests stay completed",
        "rules": [
            {
                "kind": "pattern_preservation",
                "rule_id": "completed-stays-completed",
                "when": {"quests": {"$qid": {"status": "completed"}}},
                "then": {"quests": {"$qid": {"status": "completed"}}},
            }
        ],
        "waivers": [],
    },
]


def make_services(tmp_path: Path, *, candidate_regressions: bool) -> ProjectServices:
    project = Project.init(tmp_path / "proj", project_id="pipeline-test", name="Pipeline")
    project.ensure_dirs()

    def factory(version: VersionRef, workdir: Path) -> MockAdapter:
        return MockAdapter(
            regressions=version.metadata.get("mock_regressions") == "true",
            game_version=version.version_id,
            workdir=workdir,
        )

    services = ProjectServices(project, adapter_factory=factory, tool_version="test-0.1")
    services.add_version(VersionRef(
        version_id="game-1.0",
        game_id="mock-game",
        label="v1.0",
        adapter="mock",
        launch=LaunchSpec(command=["true"]),
        metadata={},
    ))
    services.add_version(VersionRef(
        version_id="game-1.1",
        game_id="mock-game",
        label="v1.1",
        adapter="mock",
        launch=LaunchSpec(command=["true"]),
        metadata={"mock_regressions": "true" if candidate_regressions else "false"},
    ))
    src = tmp_path / "save.bin"
    src.write_bytes(b"MOCKSAVE-v1")
    services.fixtures.import_fixture(
        src,
        fixture_id="save-001",
        game_version_id="game-1.0",
        schema_version="1",
        description="early-game save",
        tags=["quest"],
    )
    return services


def make_scenario(**overrides) -> Scenario:
    data = {
        "schema": "cl-scenario/1",
        "scenario_id": "reactor-quest",
        "title": "Reactor quest continuation",
        "fixture_id": "save-001",
        "baseline_version_id": "game-1.0",
        "candidate_version_id": "game-1.1",
        "actions": [a.model_dump() for a in ACTIONS],
        "check_save_reload": True,
    }
    data.update(overrides)
    return Scenario.model_validate(data)


def test_clean_run_passes(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    record = services.orchestrator.run_scenario(
        make_scenario(), contracts, run_id=services.new_run_id()
    )
    assert record.verdict == "pass"
    assert record.steps and len(record.steps) == 4
    # final state: quest completed, scan unlocked on both sides
    final = record.steps[-1]
    assert final.baseline_observation["quests"]["q_reactor"]["status"] == "completed"
    assert "scan" in final.baseline_observation["abilities"]["unlocked"]
    assert "scan" in final.candidate_observation["abilities"]["unlocked"]
    # save/reload preserved on both sides
    sr = record.reproducibility.get("save_reload", {})
    assert sr.get("baseline", {}).get("status") == "preserved"
    assert sr.get("candidate", {}).get("status") == "preserved"
    services.close()


def test_regression_detected(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    record = services.orchestrator.run_scenario(
        make_scenario(), contracts, run_id=services.new_run_id()
    )
    assert record.verdict == "regression"
    # the ability rule fired; the quest rule passed
    results = {r["contract_id"]: r for r in record.contract_results}
    assert results["abilities-never-lost"]["overall"] == "violations"
    assert results["quests-stable"]["overall"] == "pass"
    verdict = results["abilities-never-lost"]["verdicts"][0]
    assert verdict["status"] == "violated"
    assert any("scan" in d for d in verdict["details"])
    # first divergence attributed to the contract at the restore_power step
    assert record.first_divergence is not None
    assert record.first_divergence["reason"] == "contract"
    assert record.first_divergence["step_index"] == 3
    services.close()


def test_waiver_turns_regression_into_waived(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts_data = json.loads(json.dumps(CONTRACTS_DATA))  # deep copy
    contracts_data[0]["waivers"] = [{
        "waiver_id": "w-scan-delayed",
        "rule_id": "abilities-superset",
        "justification": "v1.1 intentionally delays scan ability to v1.2.",
        "approved_by": "lead",
        "date": "2026-12-10",
    }]
    contracts = [load_contract_file(c) for c in contracts_data]
    record = services.orchestrator.run_scenario(
        make_scenario(), contracts, run_id=services.new_run_id()
    )
    assert record.verdict == "waived"
    results = {r["contract_id"]: r for r in record.contract_results}
    assert results["abilities-never-lost"]["overall"] == "waived_only"
    assert results["abilities-never-lost"]["verdicts"][0]["waiver_id"] == "w-scan-delayed"
    services.close()


def test_fixture_untouched_by_runs(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    fixture = services.fixtures.get("save-001")
    hash_before = sha256_file(services.fixtures.fixture_path(fixture))
    services.orchestrator.run_scenario(
        make_scenario(), contracts, run_id=services.new_run_id()
    )
    hash_after = sha256_file(services.fixtures.fixture_path(fixture))
    assert hash_before == hash_after
    services.close()


def test_run_persisted_and_queryable(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    run_id = services.new_run_id()
    record = services.orchestrator.run_scenario(make_scenario(), contracts, run_id=run_id)
    stored = services.db.get_run(run_id)
    assert stored is not None
    assert stored["verdict"] == "pass"
    assert stored["reproducibility_hash"] == record.reproducibility_hash()
    history = services.db.history_for_fixture("save-001")
    assert any(h["run_id"] == run_id for h in history)
    # run.json artifact exists
    run_file = services.project.runs_dir / run_id / "run.json"
    assert run_file.is_file()
    data = json.loads(run_file.read_text())
    assert data["run_id"] == run_id
    services.close()


def test_unknown_fixture_rejected(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False)
    scenario = make_scenario(fixture_id="does-not-exist")
    with pytest.raises(SessionError, match="unknown fixture"):
        services.orchestrator.run_scenario(scenario, [], run_id=services.new_run_id())
    services.close()


def test_session_dirs_cleaned_up(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    record = services.orchestrator.run_scenario(
        make_scenario(), contracts, run_id=services.new_run_id()
    )
    sessions = list(services.project.sessions_dir.iterdir())
    assert sessions == []  # removed after run
    assert record.reproducibility.get("workdir_retained") is None
    services.close()


def test_keep_workdir_retains_session(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    record = services.orchestrator.run_scenario(
        make_scenario(), contracts, run_id="run-keep", keep_workdir=True
    )
    retained = Path(record.reproducibility["workdir_retained"])
    assert retained.is_dir()
    assert (retained / "baseline" / "save_input.bin").is_file()
    services.close()


def test_execution_error_makes_run_inconclusive(tmp_path):
    # Candidate lacks the coil needed for restore_power -> action fails on one side.
    services = make_services(tmp_path, candidate_regressions=False)

    # Patch: make candidate fail restore_power by removing coil via a custom mock.
    class FailingCandidate(MockAdapter):
        def request(self, method, params=None, timeout=None):
            result = super().request(method, params, timeout)
            if (
                method == "execute_action"
                and params.get("action_id") == "restore_power"
                and result.get("ok")
            ):
                # simulate the candidate failing the action after the fact
                result["ok"] = False
                result["error"] = "candidate build rejected the action"
                result["observation"] = None
            return result

    def factory(version: VersionRef, workdir: Path) -> MockAdapter:
        if version.version_id == "game-1.1":
            return FailingCandidate(workdir=workdir)
        return MockAdapter(workdir=workdir)

    services._adapter_factory = factory
    services.orchestrator._adapter_factory = factory
    scenario = make_scenario()
    record = services.orchestrator.run_scenario(
        scenario, [load_contract_file(c) for c in CONTRACTS_DATA],
        run_id=services.new_run_id(),
    )
    assert record.verdict == "inconclusive"
    assert record.first_divergence is not None
    assert record.first_divergence["reason"] == "execution_error"
    services.close()