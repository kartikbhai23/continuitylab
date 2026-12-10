"""End-to-end CLI tests using click's CliRunner with mock adapter versions.

These verify the full user-facing workflow: init → version add → fixture
import → validate → run → gate → report → bundle, including stable exit codes.
"""
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from continuitylab.cli.main import cli

SCENARIO_DATA = {
    "schema": "cl-scenario/1",
    "scenario_id": "reactor-quest",
    "title": "Reactor quest continuation",
    "fixture_id": "save-001",
    "baseline_version_id": "game-1.0",
    "candidate_version_id": "game-1.1",
    "actions": [
        {"action_id": "collect_scrap"},
        {"action_id": "collect_scrap"},
        {"action_id": "craft_coil", "params": {"amount": 1}},
        {"action_id": "restore_power"},
    ],
    "contracts": ["abilities.json"],
    "check_save_reload": True,
}

CONTRACT_DATA = {
    "schema": "cl-contract/1",
    "contract_id": "abilities",
    "title": "Ability preservation",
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
}


@pytest.fixture()
def runner():
    return CliRunner()


@pytest.fixture()
def project_dir(tmp_path: Path) -> Path:
    return tmp_path / "proj"


def setup_project(runner: CliRunner, project_dir: Path, *, regressions: bool = True) -> None:
    result = runner.invoke(cli, ["init", str(project_dir), "--project-id", "cli-test",
                                 "--name", "CLI Test"])
    assert result.exit_code == 0, result.output
    result = runner.invoke(cli, ["version", "add", "game-1.0", "--game-id", "mock-game",
                                 "--adapter", "mock", "--command", "true",
                                 "--project", str(project_dir)])
    assert result.exit_code == 0, result.output
    result = runner.invoke(cli, ["version", "add", "game-1.1", "--game-id", "mock-game",
                                 "--adapter", "mock", "--command", "true",
                                 "--meta", f"mock_regressions={'true' if regressions else 'false'}",
                                 "--project", str(project_dir)])
    assert result.exit_code == 0, result.output
    save = project_dir.parent / "save.bin"
    save.write_bytes(b"CLI-TEST-SAVE")
    result = runner.invoke(cli, ["fixture", "import", str(save), "--id", "save-001",
                                 "--version", "game-1.0", "--schema", "1",
                                 "--tag", "quest", "--project", str(project_dir)])
    assert result.exit_code == 0, result.output
    (project_dir / "scenarios").mkdir(exist_ok=True)
    (project_dir / "contracts").mkdir(exist_ok=True)
    (project_dir / "scenarios" / "reactor-quest.json").write_text(json.dumps(SCENARIO_DATA))
    (project_dir / "contracts" / "abilities.json").write_text(json.dumps(CONTRACT_DATA))


def test_cli_full_workflow_pass(runner, project_dir):
    setup_project(runner, project_dir, regressions=False)
    result = runner.invoke(cli, ["run", "--scenario", str(project_dir / "scenarios" / "reactor-quest.json"),
                                 "--project", str(project_dir)])
    assert result.exit_code == 0, result.output
    assert "PASS" in result.output.upper()
    # reports exist
    exports = list((project_dir / "data" / "exports").iterdir())
    assert exports
    run_dirs = [d for d in exports if d.is_dir()]
    assert run_dirs
    report_files = list(run_dirs[0].iterdir())
    assert any(f.suffix == ".md" for f in report_files)
    assert any(f.suffix == ".html" for f in report_files)
    assert any(f.suffix == ".json" for f in report_files)


def test_cli_regression_exit_code(runner, project_dir):
    setup_project(runner, project_dir, regressions=True)
    result = runner.invoke(cli, ["run", "--scenario", str(project_dir / "scenarios" / "reactor-quest.json"),
                                 "--project", str(project_dir)])
    assert result.exit_code == 1, result.output
    assert "REGRESSION" in result.output.upper()


def test_cli_validate(runner, project_dir):
    setup_project(runner, project_dir)
    result = runner.invoke(cli, ["validate", "scenario", str(project_dir / "scenarios" / "reactor-quest.json")])
    assert result.exit_code == 0, result.output
    result = runner.invoke(cli, ["validate", "contract", str(project_dir / "contracts" / "abilities.json")])
    assert result.exit_code == 0, result.output
    # invalid contract
    bad = project_dir / "bad.json"
    bad.write_text(json.dumps({"schema": "cl-contract/1", "contract_id": "x", "rules": []}))
    result = runner.invoke(cli, ["validate", "contract", str(bad)])
    assert result.exit_code == 2


def test_cli_fixture_list_and_show(runner, project_dir):
    setup_project(runner, project_dir)
    result = runner.invoke(cli, ["fixture", "list", "--project", str(project_dir)])
    assert result.exit_code == 0
    assert "save-001" in result.output
    result = runner.invoke(cli, ["fixture", "show", "save-001", "--project", str(project_dir)])
    assert result.exit_code == 0
    assert "sha256" in result.output


def test_cli_version_list(runner, project_dir):
    setup_project(runner, project_dir)
    result = runner.invoke(cli, ["version", "list", "--project", str(project_dir)])
    assert result.exit_code == 0
    assert "game-1.0" in result.output and "game-1.1" in result.output


def test_cli_run_with_bundle(runner, project_dir):
    setup_project(runner, project_dir, regressions=True)
    result = runner.invoke(cli, ["run", "--scenario", str(project_dir / "scenarios" / "reactor-quest.json"),
                                 "--bundle", "--project", str(project_dir)])
    assert result.exit_code == 1  # regression
    bundles = list((project_dir / "data" / "exports").rglob("*.bundle.zip"))
    assert bundles
    # inspect the bundle
    result = runner.invoke(cli, ["bundle", "inspect", str(bundles[0])])
    assert result.exit_code == 0, result.output
    manifest = json.loads(result.output)
    assert manifest["bundle_format"] == "cl-bundle/1"
    assert manifest["verdict"] == "regression"


def test_cli_gate_fail_and_pass(runner, tmp_path):
    # Failing gate: regressing candidate.
    proj_fail = tmp_path / "proj-fail"
    setup_project(runner, proj_fail, regressions=True)
    config_path = proj_fail / "continuitylab.json"
    config = json.loads(config_path.read_text())
    config["gate"] = {"requirements": [{
        "requirement_id": "quest-continuity",
        "description": "Reactor quest must continue correctly in 1.1",
        "scenario": "reactor-quest",
        "require_no_regressions": True,
        "allowed_verdicts": ["pass", "waived"],
    }]}
    config_path.write_text(json.dumps(config))
    result = runner.invoke(cli, ["gate", "--project", str(proj_fail)])
    assert result.exit_code == 1, result.output
    assert "FAIL" in result.output

    # Passing gate: clean candidate.
    proj_pass = tmp_path / "proj-pass"
    setup_project(runner, proj_pass, regressions=False)
    config_path = proj_pass / "continuitylab.json"
    config = json.loads(config_path.read_text())
    config["gate"] = {"requirements": [{
        "requirement_id": "quest-continuity",
        "scenario": "reactor-quest",
        "allowed_verdicts": ["pass", "waived"],
    }]}
    config_path.write_text(json.dumps(config))
    result = runner.invoke(cli, ["gate", "--project", str(proj_pass)])
    assert result.exit_code == 0, result.output
    assert "PASSED" in result.output


def test_cli_unknown_project(runner, tmp_path):
    result = runner.invoke(cli, ["version", "list", "--project", str(tmp_path / "nope")])
    assert result.exit_code == 2


def test_cli_explore_finds_regression(runner, project_dir):
    setup_project(runner, project_dir, regressions=True)
    result = runner.invoke(cli, ["explore",
                                 "--scenario", str(project_dir / "scenarios" / "reactor-quest.json"),
                                 "--project", str(project_dir)])
    # Regressions found → exit 1.
    assert result.exit_code == 1, result.output
    assert "violation" in result.output.lower()


def test_cli_explore_clean_is_conclusive_or_inconclusive(runner, project_dir):
    setup_project(runner, project_dir, regressions=False)
    result = runner.invoke(cli, ["explore",
                                 "--scenario", str(project_dir / "scenarios" / "reactor-quest.json"),
                                 "--project", str(project_dir)])
    # No regressions: exit 0 (complete) or 4 (inconclusive — the mock state
    # space is unbounded, so limits are typically hit). Never 1.
    assert result.exit_code in (0, 4), result.output
    assert "violation" not in result.output.lower()


def test_cli_explore_json_output(runner, project_dir):
    setup_project(runner, project_dir, regressions=True)
    result = runner.invoke(cli, ["explore",
                                 "--scenario", str(project_dir / "scenarios" / "reactor-quest.json"),
                                 "--project", str(project_dir), "--json"])
    assert result.exit_code == 1, result.output
    payload = json.loads(result.output)
    assert payload["has_regressions"] is True
    assert payload["outcome"] in ("complete", "partial_limit")
    assert payload["violations"]


def test_cli_run_minimise(runner, project_dir):
    setup_project(runner, project_dir, regressions=True)
    result = runner.invoke(cli, ["run",
                                 "--scenario", str(project_dir / "scenarios" / "reactor-quest.json"),
                                 "--project", str(project_dir), "--minimise"])
    # Regression found → exit 1; minimised reproduction reported.
    assert result.exit_code == 1, result.output
    assert "minimised reproduction" in result.output
    # The scenario sequence is reduced (collect_scrap ×2 are redundant).
    assert "craft_coil" in result.output and "restore_power" in result.output


def test_cli_run_minimise_skipped_on_pass(runner, project_dir):
    setup_project(runner, project_dir, regressions=False)
    result = runner.invoke(cli, ["run",
                                 "--scenario", str(project_dir / "scenarios" / "reactor-quest.json"),
                                 "--project", str(project_dir), "--minimise"])
    assert result.exit_code == 0, result.output
    # No regression → no minimisation section.
    assert "minimised reproduction" not in result.output

def test_cli_demo(runner, tmp_path):
    # Self-contained demo: scaffolds a project, detects the injected regression,
    # minimises it and exits 1.
    target = tmp_path / "demo"
    result = runner.invoke(cli, ["demo", "--dir", str(target)])
    assert result.exit_code == 1, result.output
    assert "REGRESSION" in result.output
    assert "minimised reproduction" in result.output
    assert (target / "continuitylab.json").is_file()
    assert (target / "contracts" / "abilities.json").is_file()
    assert (target / "scenarios" / "demo-quest.json").is_file()
