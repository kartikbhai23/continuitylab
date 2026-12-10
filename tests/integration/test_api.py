"""API integration tests using FastAPI TestClient with mock adapter versions."""
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from continuitylab.api import create_app
from continuitylab.config import Project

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
def client(tmp_path: Path):
    project_dir = tmp_path / "proj"
    project = Project.init(project_dir, project_id="api-test", name="API Test")
    project.ensure_dirs()
    (project_dir / "scenarios").mkdir(exist_ok=True)
    (project_dir / "contracts").mkdir(exist_ok=True)
    (project_dir / "scenarios" / "reactor-quest.json").write_text(json.dumps(SCENARIO_DATA))
    (project_dir / "contracts" / "abilities.json").write_text(json.dumps(CONTRACT_DATA))
    save = tmp_path / "save.bin"
    save.write_bytes(b"API-TEST-SAVE")

    # Register versions + fixture through the services layer (same as CLI).
    from continuitylab.core.models import LaunchSpec, VersionRef
    from continuitylab.services import ProjectServices

    services = ProjectServices(project)
    for vid, reg in (("game-1.0", "false"), ("game-1.1", "true")):
        services.add_version(VersionRef(
            version_id=vid, game_id="mock-game", label=vid, adapter="mock",
            launch=LaunchSpec(command=["true"]),
            metadata={"mock_regressions": reg},
        ))
    services.fixtures.import_fixture(
        save, fixture_id="save-001", game_version_id="game-1.0",
        schema_version="1", description="api test save", tags=["quest"],
    )
    services.close()

    app = create_app(project_dir)
    with TestClient(app, base_url="http://127.0.0.1") as c:
        yield c


def _wait_for_job(client: TestClient, job_id: str, timeout: float = 30.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = client.get(f"/api/jobs/{job_id}").json()
        if data["status"] in ("succeeded", "failed"):
            return data
        time.sleep(0.05)
    pytest.fail(f"job {job_id} did not finish within {timeout}s")


def test_health_and_project(client):
    data = client.get("/api/health").json()
    assert data["status"] == "ok"
    assert data["project_id"] == "api-test"
    proj = client.get("/api/project").json()
    assert len(proj["versions"]) == 2


def test_list_resources(client):
    versions = client.get("/api/versions").json()
    assert {v["version_id"] for v in versions} == {"game-1.0", "game-1.1"}
    fixtures = client.get("/api/fixtures").json()
    assert fixtures[0]["fixture_id"] == "save-001"
    contracts = client.get("/api/contracts").json()
    assert contracts[0]["contract_id"] == "abilities"
    assert contracts[0]["valid"] is True
    scenarios = client.get("/api/scenarios").json()
    assert scenarios[0]["scenario_id"] == "reactor-quest"


def test_contract_live_validation(client):
    ok = client.post("/api/contracts/validate", json={"data": CONTRACT_DATA}).json()
    assert ok["valid"] is True
    bad = client.post("/api/contracts/validate", json={"data": {
        "schema": "cl-contract/1", "contract_id": "x", "rules": []}}).json()
    assert bad["valid"] is False
    # unknown rule kind rejected
    bad2 = client.post("/api/contracts/validate", json={"data": {
        "schema": "cl-contract/1", "contract_id": "x",
        "rules": [{"kind": "execute_python", "rule_id": "r1"}]}}).json()
    assert bad2["valid"] is False


def test_scenario_live_validation(client):
    ok = client.post("/api/scenarios/validate", json={"data": SCENARIO_DATA}).json()
    assert ok["valid"] is True
    bad = client.post("/api/scenarios/validate", json={"data": {"schema": "wrong"}}).json()
    assert bad["valid"] is False


def test_run_job_end_to_end(client):
    resp = client.post("/api/runs", json={"scenario_id": "reactor-quest"})
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]
    job = _wait_for_job(client, job_id)
    assert job["status"] == "succeeded", job.get("error")
    result = job["result"]
    assert result["verdict"] == "regression"  # candidate has mock regressions
    run_id = result["run_id"]
    # run is queryable
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["verdict"] == "regression"
    # reports
    md = client.get(f"/api/runs/{run_id}/report.md")
    assert md.status_code == 200 and "REGRESSION" in md.text
    html = client.get(f"/api/runs/{run_id}/report.html")
    assert html.status_code == 200 and "REGRESSION" in html.text
    js = client.get(f"/api/runs/{run_id}/report.json").json()
    assert js["verdict"] == "regression"
    # bundle
    bundle = client.post(f"/api/runs/{run_id}/bundle")
    assert bundle.status_code == 200
    dl = client.get(f"/api/bundles/{run_id}/download")
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/zip"


def test_run_unknown_scenario(client):
    resp = client.post("/api/runs", json={"scenario_id": "nope"})
    assert resp.status_code == 404


def test_explore_job_end_to_end(client):
    resp = client.post("/api/explore", json={"scenario_id": "reactor-quest"})
    assert resp.status_code == 202
    job_id = resp.json()["job_id"]
    job = _wait_for_job(client, job_id)
    assert job["status"] == "succeeded", job.get("error")
    result = job["result"]
    assert result["outcome"] in ("complete", "partial_limit")
    assert result["has_regressions"] is True  # candidate has mock regressions
    assert result["states_explored"] > 0


def test_run_with_minimise(client):
    resp = client.post("/api/runs", json={"scenario_id": "reactor-quest", "minimise": True})
    assert resp.status_code == 202
    job = _wait_for_job(client, resp.json()["job_id"])
    assert job["status"] == "succeeded", job.get("error")
    result = job["result"]
    assert result["verdict"] == "regression"
    minimisation = result["reproducibility"].get("minimisation")
    assert minimisation is not None
    assert minimisation["reproduced"] is True
    ids = [a["action_id"] for a in minimisation["minimised_sequence"]]
    # collect_scrap ×2 are redundant; the minimum is craft_coil → restore_power.
    assert ids == ["craft_coil", "restore_power"]


def test_fixture_import_via_api(client, tmp_path):
    save2 = tmp_path / "save2.bin"
    save2.write_bytes(b"SECOND-SAVE")
    resp = client.post("/api/fixtures/import", json={
        "path": str(save2), "fixture_id": "save-002",
        "game_version_id": "game-1.0", "schema_version": "1", "tags": ["late"],
    })
    assert resp.status_code == 201
    assert resp.json()["fixture_id"] == "save-002"
    # Re-import of the SAME content under the same id is idempotent (ADR-0005).
    resp_idem = client.post("/api/fixtures/import", json={
        "path": str(save2), "fixture_id": "save-002",
        "game_version_id": "game-1.0",
    })
    assert resp_idem.status_code == 201
    # Different content under the SAME id is rejected (write-once museum).
    save3 = tmp_path / "save3.bin"
    save3.write_bytes(b"DIFFERENT-CONTENT")
    resp2 = client.post("/api/fixtures/import", json={
        "path": str(save3), "fixture_id": "save-002",
        "game_version_id": "game-1.0",
    })
    assert resp2.status_code in (400, 422)


def test_diagnostics(client):
    data = client.get("/api/diagnostics").json()
    assert data["counts"]["versions"] == 2
    assert data["counts"]["fixtures"] == 1
    assert data["counts"]["contracts"] == 1
    assert data["counts"]["scenarios"] == 1


def test_version_add_remove_via_api(client):
    resp = client.post("/api/versions", json={
        "version_id": "game-1.2", "game_id": "mock-game", "label": "v1.2",
        "adapter": "mock", "command": ["true"],
    })
    assert resp.status_code == 201
    versions = client.get("/api/versions").json()
    assert "game-1.2" in {v["version_id"] for v in versions}
    resp = client.delete("/api/versions/game-1.2")
    assert resp.status_code == 200
    resp = client.delete("/api/versions/game-1.2")
    assert resp.status_code == 404