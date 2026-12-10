"""Integration tests for the bounded explorer with the mock adapter.

These verify: regression discovery through action-space traversal, deterministic
seeding, limit enforcement (max_states / max_depth / timeout), honest outcomes,
and non-reproducibility detection.
"""
from pathlib import Path
from typing import Any

import pytest

from continuitylab.adapters.base import MockAdapter
from continuitylab.config import Project
from continuitylab.contracts.schema import load_contract_file
from continuitylab.core.models import (
    ActionDef,
    ExplorationLimits,
    LaunchSpec,
    Scenario,
    VersionRef,
)
from continuitylab.exploration import BoundedExplorer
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


def make_services(tmp_path: Path, *, candidate_regressions: bool, adapter_wrapper=None) -> ProjectServices:
    project = Project.init(tmp_path / "proj", project_id="explore-test", name="Explore")
    project.ensure_dirs()

    def factory(version: VersionRef, workdir: Path):
        adapter = MockAdapter(
            regressions=version.metadata.get("mock_regressions") == "true",
            game_version=version.version_id,
            workdir=workdir,
        )
        if adapter_wrapper is not None:
            adapter = adapter_wrapper(adapter)
        return adapter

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


def make_scenario(**overrides) -> Scenario:
    data = {
        "schema": "cl-scenario/1",
        "scenario_id": "explore-reactor",
        "title": "Explore reactor quest space",
        "fixture_id": "save-001",
        "baseline_version_id": "game-1.0",
        "candidate_version_id": "game-1.1",
        "exploration": {"max_depth": 4, "max_states": 100, "max_actions_per_state": 6,
                        "timeout_seconds": 60, "seed": 42},
    }
    data.update(overrides)
    return Scenario.model_validate(data)


def test_exploration_finds_regression(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    explorer = BoundedExplorer(services.orchestrator)
    result = explorer.explore(make_scenario(), contracts, run_id="exp-1")

    assert result.outcome in ("complete", "partial_limit")  # limit may bound it
    assert result.has_regressions
    assert result.violations, "expected at least one ability violation"
    # The violating sequence must contain craft_coil before restore_power.
    seq_ids = [a["action_id"] for a in result.violations[0].sequence]
    assert "craft_coil" in seq_ids and "restore_power" in seq_ids
    assert seq_ids.index("craft_coil") < seq_ids.index("restore_power")
    assert result.violations[0].rule_id == "abilities-superset"
    assert result.is_conclusive == (result.outcome == "complete")


def test_exploration_clean_no_violations(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    explorer = BoundedExplorer(services.orchestrator)
    result = explorer.explore(make_scenario(), contracts, run_id="exp-2")
    assert not result.has_regressions
    assert result.violations == []
    assert result.states_explored > 0


def test_exploration_deterministic_with_seed(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    scenario = make_scenario(exploration={"max_depth": 3, "max_states": 50, "seed": 7})
    r1 = BoundedExplorer(services.orchestrator).explore(scenario, contracts, run_id="exp-a")
    r2 = BoundedExplorer(services.orchestrator).explore(scenario, contracts, run_id="exp-b")
    assert r1.states_explored == r2.states_explored
    assert len(r1.violations) == len(r2.violations)
    assert [v.rule_id for v in r1.violations] == [v.rule_id for v in r2.violations]
    # Same seed → same first violation sequence.
    if r1.violations and r2.violations:
        assert r1.violations[0].sequence == r2.violations[0].sequence


def test_different_seeds_explore_differently(tmp_path):
    # Not guaranteed to differ, but the mechanism must accept different seeds.
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    s1 = make_scenario(exploration={"max_depth": 4, "max_states": 60, "seed": 1})
    s2 = make_scenario(exploration={"max_depth": 4, "max_states": 60, "seed": 999})
    r1 = BoundedExplorer(services.orchestrator).explore(s1, contracts, run_id="exp-s1")
    r2 = BoundedExplorer(services.orchestrator).explore(s2, contracts, run_id="exp-s2")
    assert r1.seed == 1 and r2.seed == 999
    assert r1.outcome in ("complete", "partial_limit")


def test_max_depth_bounds_exploration(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    # The regression needs depth >= 2 (craft_coil then restore_power).
    # max_depth=1 must not find it.
    scenario = make_scenario(exploration={"max_depth": 1, "max_states": 100, "seed": 42})
    result = BoundedExplorer(services.orchestrator).explore(scenario, contracts, run_id="exp-d1")
    assert result.max_depth_reached <= 1
    assert not result.has_regressions


def test_max_states_triggers_partial_limit(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    scenario = make_scenario(exploration={"max_depth": 6, "max_states": 3, "seed": 42})
    result = BoundedExplorer(services.orchestrator).explore(scenario, contracts, run_id="exp-ml")
    assert result.outcome == "partial_limit"
    assert result.states_explored <= 3
    assert not result.is_conclusive


def test_timeout_triggers_partial_timeout(tmp_path):
    services = make_services(tmp_path, candidate_regressions=True)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    scenario = make_scenario(exploration={"max_depth": 6, "max_states": 1000,
                                          "timeout_seconds": 0.0001, "seed": 42})
    result = BoundedExplorer(services.orchestrator).explore(scenario, contracts, run_id="exp-to")
    assert result.outcome == "partial_timeout"
    assert not result.is_conclusive


class FlakyObserveAdapter:
    """Wraps an adapter so consecutive observe_state calls differ (non-determinism)."""

    def __init__(self, inner):
        self._inner = inner
        self._tick = 0

    def hello(self):
        return self._inner.hello()

    def request(self, method, params=None, timeout=None):
        result = self._inner.request(method, params, timeout)
        if method == "observe_state" and isinstance(result, dict):
            self._tick += 1
            obs = dict(result.get("observations", {}))
            obs["_tick"] = self._tick
            result["observations"] = obs
        return result

    def terminate(self):
        return self._inner.terminate()

    @property
    def log_path(self):
        return self._inner.log_path


def test_non_reproducible_detected(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False,
                             adapter_wrapper=lambda a: FlakyObserveAdapter(a))
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    scenario = make_scenario(exploration={"max_depth": 2, "max_states": 50, "seed": 42})
    result = BoundedExplorer(services.orchestrator).explore(scenario, contracts, run_id="exp-nr")
    assert result.outcome == "non_reproducible"
    assert result.error and "deterministic" in result.error
    assert not result.is_conclusive


def test_unknown_fixture_fails(tmp_path):
    services = make_services(tmp_path, candidate_regressions=False)
    contracts = [load_contract_file(c) for c in CONTRACTS_DATA]
    scenario = make_scenario(fixture_id="does-not-exist")
    result = BoundedExplorer(services.orchestrator).explore(scenario, contracts, run_id="exp-bad")
    assert result.outcome == "failed"
    assert result.error

class ConvergingAdapter:
    """Adapter wrapper exposing two actions that converge to identical states.

    ``alpha`` and ``beta`` both map to the same inner effect (collect one
    scrap), so every action sequence of a given length reaches the same state
    pair. This pins the explorer's state-pair deduplication: each
    (baseline, candidate) state pair must be evaluated exactly once
    (RELEASE_AUDIT F-10a regression guard).
    """

    def __init__(self, inner):
        self._inner = inner

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def hello(self):
        result = self._inner.hello()
        profile = result.profile.model_copy(update={
            "actions": [ActionDef(action_id="alpha"), ActionDef(action_id="beta")],
        })
        return result.model_copy(update={"profile": profile})

    def request(self, method, params=None, timeout=None):
        if (
            method == "execute_action"
            and isinstance(params, dict)
            and params.get("action_id") in ("alpha", "beta")
        ):
            params = {**params, "action_id": "collect_scrap", "params": {"amount": 1}}
        return self._inner.request(method, params, timeout=timeout)


def test_state_pair_dedup_evaluates_each_pair_once(tmp_path):
    services = make_services(
        tmp_path, candidate_regressions=False, adapter_wrapper=ConvergingAdapter
    )
    events: list[tuple[str, dict]] = []
    explorer = BoundedExplorer(
        services.orchestrator,
        on_event=lambda event, data: events.append((event, data)),
    )
    scenario = make_scenario(exploration={
        "max_depth": 3, "max_states": 50, "max_actions_per_state": 6,
        "timeout_seconds": 60, "seed": 7,
    })
    result = explorer.explore(scenario, [], run_id="exp-dedup")
    discovered = [d for e, d in events if e == "state_discovered"]
    # Depths 0..3 with two converging actions: unique states are the four
    # collect counts (0..3). Without pair dedup all 15 sequences would be
    # re-evaluated (1+2+4+8), so states_explored would exceed 4.
    assert result.states_explored == 4, f"dedup failed: {result.states_explored} states"
    assert len(discovered) == 4
    assert result.outcome == "complete"
