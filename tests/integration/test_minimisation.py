"""Integration tests for ddmin-style minimisation with the mock adapter.

The mock regression (restore_power does not unlock 'scan') reproduces with the
short sequence [craft_coil, restore_power]; the minimiser must reduce the longer
scenario sequence to that local minimum, skip dependency-invalid candidates, and
label the result honestly.
"""
from pathlib import Path

import pytest

from continuitylab.adapters.base import MockAdapter
from continuitylab.config import Project
from continuitylab.contracts.schema import load_contract_file
from continuitylab.core.models import ActionSpec, LaunchSpec, Scenario, VersionRef
from continuitylab.minimisation import DdminMinimiser, LABEL
from continuitylab.services import ProjectServices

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
]

LONG_SEQUENCE = [
    ActionSpec(action_id="collect_scrap"),
    ActionSpec(action_id="collect_scrap"),
    ActionSpec(action_id="craft_coil", params={"amount": 1}),
    ActionSpec(action_id="restore_power"),
]


def make_services(tmp_path: Path, *, candidate_regressions: bool) -> ProjectServices:
    project = Project.init(tmp_path / "proj", project_id="min-test", name="Minimise")
    project.ensure_dirs()

    def factory(version: VersionRef, workdir: Path):
        return MockAdapter(
            regressions=version.metadata.get("mock_regressions") == "true",
            game_version=version.version_id,
            workdir=workdir,
        )

    services = ProjectServices(project, adapter_factory=factory, tool_version="test-0.1")
    services.add_version(VersionRef(
        version_id="game-1.0", game_id="mock-game", label="v1.0",
        adapter="mock", launch=LaunchSpec(command=["true"]), metadata={},
    ))
    services.add_version(VersionRef(
        version_id="game-1.1", game_id="mock-game", label="v1.1",
        adapter="mock", launch=LaunchSpec(command=["true"]),
        metadata={"mock_regressions": "true" if candidate_regressions else "false"},
    ))
    src = tmp_path / "save.bin"
    src.write_bytes(b"MOCKSAVE-v1")
    services.fixtures.import_fixture(
        src, fixture_id="save-001", game_version_id="game-1.0",
        schema_version="1", description="early-game save", tags=["quest"],
    )
    return services


def make_scenario() -> Scenario:
    return Scenario.model_validate({
        "schema": "cl-scenario/1",
        "scenario_id": "min-reactor",
        "fixture_id": "save-001",
        "baseline_version_id": "game-1.0",
        "candidate_version_id": "game-1.1",
        "actions": [a.model_dump() for a in LONG_SEQUENCE],
        "check_save_reload": True,
    })


def test_minimiser_reduces_to_local_minimum(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    minimiser = DdminMinimiser(services.orchestrator, contracts, run_id_prefix="t-min")
    result = minimiser.minimise(make_scenario(), LONG_SEQUENCE)

    assert result.reproduced is True
    ids = [a["action_id"] for a in result.minimised_sequence]
    # The regression needs a coil (craft_coil) then restore_power; collect_scrap
    # is redundant because the fixture already has 4 scrap.
    assert ids == ["craft_coil", "restore_power"]
    assert result.label == LABEL
    assert result.runs_performed >= 3
    # Removing restore_power alone breaks its coil precondition → invalid, skipped.
    assert result.invalid_candidates >= 1


def test_minimiser_no_regression_is_unchanged(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    minimiser = DdminMinimiser(services.orchestrator, contracts, run_id_prefix="t-min2")
    result = minimiser.minimise(make_scenario(), LONG_SEQUENCE)
    # Starting sequence does not fail → nothing to minimise.
    assert result.reproduced is False
    assert [a["action_id"] for a in result.minimised_sequence] == [
        "collect_scrap", "collect_scrap", "craft_coil", "restore_power"
    ]


def test_minimiser_dependency_awareness(tmp_path):
    # restore_power requires a coil, which only craft_coil produces. Removing
    # craft_coil makes restore_power fail its precondition (invalid), so the
    # minimiser must keep the prerequisite rather than reduce to a bare
    # restore_power that no longer exercises the fault.
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    sequence = [
        ActionSpec(action_id="collect_scrap"),
        ActionSpec(action_id="craft_coil", params={"amount": 1}),
        ActionSpec(action_id="craft_coil", params={"amount": 1}),
        ActionSpec(action_id="restore_power"),
    ]
    minimiser = DdminMinimiser(services.orchestrator, contracts, run_id_prefix="t-min3")
    result = minimiser.minimise(make_scenario(), sequence)
    assert result.reproduced is True
    ids = [a["action_id"] for a in result.minimised_sequence]
    # The fault triggers on the first restore_power after a coil exists, so the
    # local minimum keeps one craft_coil (the prerequisite) + restore_power.
    assert ids == ["craft_coil", "restore_power"]
    assert result.invalid_candidates >= 1  # bare restore_power was invalid


def test_minimiser_result_serialisable(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    minimiser = DdminMinimiser(services.orchestrator, contracts, run_id_prefix="t-min4")
    result = minimiser.minimise(make_scenario(), LONG_SEQUENCE)
    import json
    payload = json.loads(json.dumps(result.to_dict()))
    assert payload["label"] == LABEL
    assert payload["reproduced"] is True
    assert payload["minimised_sequence"]