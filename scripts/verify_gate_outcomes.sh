#!/usr/bin/env bash
# Verify BOTH release-gate outcomes for a release candidate:
#   - regressed candidate  -> `continuitylab gate` exits 1 (blocks)
#   - corrected candidate  -> `continuitylab gate` exits 0 (passes)
#
# Uses the mock adapter, so no Godot binary is required. The regressed project
# is scaffolded by `continuitylab demo` (candidate carries mock_regressions);
# the corrected project re-registers the same scenario/contracts with a
# non-regressed candidate.
#
# Usage: scripts/verify_gate_outcomes.sh [work-dir]
# Env:   CONTINUITYLAB_BIN  CLI to use (default: continuitylab on PATH)
set -euo pipefail

CLI=${CONTINUITYLAB_BIN:-continuitylab}
WORK=${1:-$(mktemp -d)}
rm -rf "$WORK"
mkdir -p "$WORK"
cd "$WORK"

# 1. Regressed candidate (demo-1.1 with mock_regressions=true).
"$CLI" demo --dir regressed --force >/dev/null 2>&1 || true

# 2. Corrected candidate project: same game id, same contracts and scenarios,
#    but the candidate build reports no mock regressions.
"$CLI" init corrected --project-id gate-corrected --name "Gate corrected check" >/dev/null
rm -rf corrected/contracts corrected/scenarios
cp -r regressed/contracts corrected/
cp -r regressed/scenarios corrected/
"$CLI" version add demo-1.0 --project corrected --game-id demo-game \
  --label "v1.0 baseline" --adapter mock --command true \
  --meta mock_regressions=false >/dev/null
"$CLI" version add demo-1.1 --project corrected --game-id demo-game \
  --label "v1.1 corrected" --adapter mock --command true \
  --meta mock_regressions=false >/dev/null
"$CLI" fixture import regressed/demo-save.bin --id demo-save-001 \
  --version demo-1.0 --project corrected >/dev/null

# 3. Identical strict gate requirement in both projects.
python3 - <<'PY'
import json, pathlib
for name in ("regressed", "corrected"):
    p = pathlib.Path(name) / "continuitylab.json"
    cfg = json.loads(p.read_text())
    cfg["gate"] = {"requirements": [{
        "requirement_id": "quest-continuity",
        "description": "Reactor quest must continue in the candidate",
        "scenario": "demo-quest",
        "require_no_regressions": True,
        "allowed_verdicts": ["pass", "waived"],
    }]}
    p.write_text(json.dumps(cfg, indent=2))
PY

# 4. Assert both outcomes.
set +e
"$CLI" gate --project regressed >regressed.log 2>&1
regressed_code=$?
"$CLI" gate --project corrected >corrected.log 2>&1
corrected_code=$?
set -e

if [ "$regressed_code" -ne 1 ]; then
  echo "FAIL: regressed candidate was not blocked (gate exit $regressed_code, expected 1)"
  tail -5 regressed.log
  exit 1
fi
if [ "$corrected_code" -ne 0 ]; then
  echo "FAIL: corrected candidate did not pass the gate (gate exit $corrected_code, expected 0)"
  tail -8 corrected.log
  exit 1
fi
echo "gate outcomes verified: regressed=1 (blocked), corrected=0 (passed)"