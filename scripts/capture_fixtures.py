#!/usr/bin/env python3
"""M5: capture gameplay fixtures from the materialised game builds.

Launches the materialised v1.0 (and v1.1) builds headless via the cl_protocol:1
adapter, executes scripted gameplay through REAL game actions (the same action
functions the UI uses), and copies the resulting saves into
examples/demo-project/fixtures/. These are real saves produced by the game
systems — not hand-authored files.

Fixtures captured:
  outpost-v1.0-earlygame.save  (schema 1: explore + talk, pre-progression)
  outpost-v1.0-midgame.save    (schema 1: coil crafted, override unlocked)
  outpost-v1.0-endgame.save    (schema 1: power + comms + medkit, all quests done)
  outpost-v1.1-midgame.save    (schema 2: v1.1-era save for migration testing)

A manifest.json with schema versions + sha256 hashes is written alongside.

Requires the materialised builds (run scripts/materialise_versions.sh first, or
let this script do it). Godot binary: $CONTINUITYLAB_GODOT_BIN or the default
tool path.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GODOT = os.environ.get("CONTINUITYLAB_GODOT_BIN", "<private-home>/AI/tools/godot-4.7.2/godot")
BUILD = REPO / "build"
FIXTURES = REPO / "examples" / "demo-project" / "fixtures"
MATERIALISE = REPO / "scripts" / "materialise_versions.sh"


class AdapterClient:
    """Minimal cl_protocol:1 client mirroring the engine's ProcessAdapter."""

    def __init__(self, game_dir: Path, xdg_dir: Path):
        self.proc = subprocess.Popen(
            [GODOT, "--headless", "--no-header", "--path", str(game_dir), "--", "--adapter"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
            env={**os.environ, "XDG_DATA_HOME": str(xdg_dir)},
            cwd=str(BUILD),
        )
        self._rid = 0

    def request(self, method: str, params: dict | None = None):
        self._rid += 1
        request = {"cl_protocol": 1, "type": "request", "id": f"{method}-{self._rid}", "method": method}
        if params is not None:
            request["params"] = params
        self.proc.stdin.write(json.dumps(request, separators=(",", ":")) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError(f"adapter EOF during {method}")
        response = json.loads(line)
        if not response.get("ok"):
            error = response.get("error", {})
            raise RuntimeError(f"{method} failed: {error.get('code')}: {error.get('message')}")
        return response.get("result")

    def action(self, action_id: str, params: dict | None = None):
        result = self.request("execute_action", {"action_id": action_id, "params": params or {}})
        if not result.get("ok"):
            raise RuntimeError(f"action {action_id} failed (game-level): {result.get('error')}")
        return result

    def save(self, fixture_name: str) -> Path:
        result = self.action("save_game")
        save_path = Path(result["save_path"])
        if not save_path.is_file():
            raise RuntimeError(f"save_game reported {save_path} but it does not exist")
        destination = FIXTURES / fixture_name
        shutil.copyfile(save_path, destination)
        return destination

    def close(self) -> int:
        try:
            self.request("terminate")
        except Exception:
            pass
        self.proc.wait(timeout=15)
        # Drain stderr so the pipe never blocks a future run.
        self.proc.stderr.read()
        return self.proc.returncode


def ensure_builds() -> None:
    missing = [name for name in ("game-v1.0", "game-v1.1") if not (BUILD / name / "project.godot").is_file()]
    if missing:
        print(f"missing materialised builds {missing}; running materialise_versions.sh --force")
        subprocess.run([str(MATERIALISE), "--force"], check=True)


def capture_v10() -> None:
    client = AdapterClient(BUILD / "game-v1.0", BUILD / ".xdg-v10")
    try:
        hello = client.request("hello")
        print(f"v1.0 hello: {hello['game']['id']} {hello['game']['version']} schema {hello['save_schema_version']}")
        # earlygame: a little exploration + first contact with Ren.
        client.action("explore", {"region": "med_bay"})
        client.action("talk_ren", {"topic": "general"})
        print("  captured", client.save("outpost-v1.0-earlygame.save").name)
        # midgame: reactor briefing, lab scavenge, first coil.
        client.action("talk_ren", {"topic": "reactor"})
        client.action("explore", {"region": "lab"})
        client.action("collect_scrap", {"amount": 3})
        client.action("craft_coil", {"amount": 1})
        print("  captured", client.save("outpost-v1.0-midgame.save").name)
        # endgame: full progression — power, comms, medkit.
        client.action("talk_ren", {"topic": "scrap"})
        client.action("explore", {"region": "reactor_core"})
        client.action("restore_power")
        client.action("scan_area")
        client.action("explore", {"region": "comms_array"})
        client.action("restore_comms")
        client.action("craft_coil", {"amount": 1})
        client.action("craft_medkit")
        print("  captured", client.save("outpost-v1.0-endgame.save").name)
    finally:
        print(f"v1.0 capture exit code: {client.close()}")


def capture_v11() -> None:
    client = AdapterClient(BUILD / "game-v1.1", BUILD / ".xdg-v11")
    try:
        hello = client.request("hello")
        print(f"v1.1 hello: {hello['game']['id']} {hello['game']['version']} schema {hello['save_schema_version']}")
        # v1.1-era midgame save (schema 2) for migration testing.
        client.action("talk_ren", {"topic": "reactor"})
        client.action("explore", {"region": "lab"})
        client.action("collect_scrap", {"amount": 3})
        client.action("craft_coil", {"amount": 1})
        print("  captured", client.save("outpost-v1.1-midgame.save").name)
    finally:
        print(f"v1.1 capture exit code: {client.close()}")


def write_manifest() -> None:
    manifest = {"fixtures": []}
    for path in sorted(FIXTURES.glob("outpost-*.save")):
        data = json.loads(path.read_text())
        entry = {
            "file": path.name,
            "schema_version": data.get("schema_version"),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size,
        }
        manifest["fixtures"].append(entry)
        print(f"  {entry['file']}: schema {entry['schema_version']} sha256 {entry['sha256']}")
    manifest_path = FIXTURES / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"manifest written to {manifest_path}")


def main() -> int:
    if not Path(GODOT).is_file():
        print(f"error: godot binary not found at {GODOT}", file=sys.stderr)
        return 1
    FIXTURES.mkdir(parents=True, exist_ok=True)
    ensure_builds()
    capture_v10()
    capture_v11()
    write_manifest()
    print(f"fixtures captured to {FIXTURES}")
    return 0


if __name__ == "__main__":
    sys.exit(main())