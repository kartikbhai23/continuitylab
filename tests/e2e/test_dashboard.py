"""End-to-end dashboard test: serve a real project and verify the built SPA
renders with live backend data (no placeholders), with no console/page errors.

Skipped automatically when Playwright or a Chromium build is unavailable.

Run with:  .venv/bin/python -m pytest tests/e2e/test_dashboard.py -q
"""
from __future__ import annotations

import json
import pathlib
import threading
import time

import pytest

from continuitylab.api import create_app
from continuitylab.config import Project
from continuitylab.core.models import LaunchSpec, VersionRef

REPO = pathlib.Path(__file__).resolve().parents[2]
DIST = REPO / "dashboard" / "dist"

CONTRACT = {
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
SCENARIO = {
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


def _playwright_available() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
    except Exception:
        return False
    return DIST.joinpath("index.html").is_file()


pytestmark = pytest.mark.skipif(
    not _playwright_available(),
    reason="playwright + dashboard/dist not available",
)


@pytest.fixture(scope="module")
def served_project(tmp_path_factory):
    """Set up a project with real data and serve it; yields the base URL."""
    import uvicorn
    from fastapi.testclient import TestClient

    proj_dir = tmp_path_factory.mktemp("dashproj") / "proj"
    project = Project.init(proj_dir, project_id="dash-e2e", name="Dashboard E2E")
    project.ensure_dirs()
    project.add_version(VersionRef(
        version_id="game-1.0", game_id="mock-game", label="v1.0", adapter="mock",
        launch=LaunchSpec(command=["true"]), metadata={"mock_regressions": "false"}))
    project.add_version(VersionRef(
        version_id="game-1.1", game_id="mock-game", label="v1.1", adapter="mock",
        launch=LaunchSpec(command=["true"]), metadata={"mock_regressions": "true"}))
    project.save_config()

    save = proj_dir.parent / "save.bin"
    save.write_bytes(b"DASH-E2E-SAVE")

    app = create_app(proj_dir)
    client = TestClient(app, base_url="http://127.0.0.1")
    client.post("/api/fixtures/import", json={
        "path": str(save), "fixture_id": "save-001", "game_version_id": "game-1.0",
        "schema_version": "1", "description": "e2e save", "tags": ["e2e"]})
    (proj_dir / "contracts").mkdir(exist_ok=True)
    (proj_dir / "contracts" / "abilities.json").write_text(json.dumps(CONTRACT))
    (proj_dir / "scenarios").mkdir(exist_ok=True)
    (proj_dir / "scenarios" / "reactor-quest.json").write_text(json.dumps(SCENARIO))

    def wait_job(job_id: str) -> dict:
        for _ in range(300):
            j = client.get(f"/api/jobs/{job_id}?include_events=true").json()
            if j["status"] in ("succeeded", "failed", "cancelled"):
                return j
            time.sleep(0.1)
        raise RuntimeError(f"job {job_id} did not finish")

    wait_job(client.post("/api/runs", json={"scenario_id": "reactor-quest", "minimise": True}).json()["job_id"])
    wait_job(client.post("/api/explore", json={"scenario_id": "reactor-quest"}).json()["job_id"])

    config = uvicorn.Config(app, host="127.0.0.1", port=8899, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        try:
            import httpx
            httpx.get("http://127.0.0.1:8899/api/health", timeout=1.0)
            break
        except Exception:
            time.sleep(0.1)
    yield "http://127.0.0.1:8899"
    server.should_exit = True
    thread.join(timeout=5)


def test_dashboard_renders_with_real_data(served_project):
    from playwright.sync_api import sync_playwright

    base = served_project
    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))

        page.goto(base + "/#/overview", wait_until="networkidle")
        page.wait_for_selector(".brand-name", timeout=10000)
        assert page.text_content(".brand-name") == "ContinuityLab"
        assert page.locator(".nav-item").count() >= 8
        assert page.locator(".stat").count() >= 5

        page.goto(base + "/#/runs", wait_until="networkidle")
        page.wait_for_timeout(500)
        assert page.locator(".table tbody tr").count() >= 1

        page.locator(".table tbody tr").first.click()
        page.wait_for_timeout(700)
        assert "regression" in (page.text_content("h1") or "").lower()
        assert page.locator("text=Minimised reproduction").count() >= 1
        assert page.locator("text=craft_coil").count() >= 1

        page.goto(base + "/#/fixtures", wait_until="networkidle")
        page.wait_for_timeout(400)
        assert page.locator(".table tbody tr").count() >= 1

        page.goto(base + "/#/contracts", wait_until="networkidle")
        page.wait_for_timeout(900)
        # Strict: the success banner reads "✓ Valid contract"; a substring match
        # on "Valid contract" would also hit "invalid contract file" errors.
        result_text = page.locator(".validate-result").inner_text()
        assert "Valid contract" in result_text and "invalid" not in result_text.lower()

        page.goto(base + "/#/settings", wait_until="networkidle")
        page.wait_for_timeout(400)
        assert page.locator("text=Storage paths").count() >= 1

        browser.close()

    assert not page_errors, f"page errors: {page_errors}"
    assert not console_errors, f"console errors: {console_errors}"