"""Reproduction bundle export/import.

A bundle is a zip containing everything needed to understand and re-run a
compatibility run: the run record, generated reports, the scenario and contract
definitions used, fixture metadata (optionally fixture bytes) and a README.

Bundles are untrusted on import: they are extracted with the safe-extraction
rules in :mod:`continuitylab.museum.imports` and never executed.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

from ..core.errors import ValidationError
from ..core.models import RunRecord
from ..museum.imports import safe_extract_zip

BUNDLE_README = """# ContinuityLab reproduction bundle

This bundle contains evidence for one compatibility run.

Contents:
- `run.json` — the full run record (steps, observations, contract results,
  reproducibility metadata).
- `report.md` / `report.html` / `report.json` — generated reports.
- `scenario.json` — the scenario definition used.
- `contracts/` — the behavioural contract files used.
- `fixture.json` — fixture metadata (id, sha256, version, schema).
  Fixture bytes are NOT included by default (they may contain player data);
  re-capture or re-import the fixture separately if needed.

To re-run: install ContinuityLab, register the same game versions, import the
same fixture (verify the sha256 in `fixture.json`), then run the scenario:

    continuitylab run --scenario scenario.json

The run record's `reproducibility_hash` lets you verify that a re-run produced
equivalent results.
"""


def export_bundle(
    record: RunRecord,
    *,
    output_path: Path,
    scenario_data: dict[str, Any] | None = None,
    contract_data: list[dict[str, Any]] | None = None,
    fixture_metadata: dict[str, Any] | None = None,
    report_paths: dict[str, Path] | None = None,
    project_name: str = "",
) -> Path:
    """Write a reproduction bundle zip. Returns the bundle path."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("README.md", BUNDLE_README)
        zf.writestr(
            "run.json",
            json.dumps(record.model_dump(mode="json"), indent=2, default=str),
        )
        if scenario_data is not None:
            zf.writestr("scenario.json", json.dumps(scenario_data, indent=2, default=str))
        for i, contract in enumerate(contract_data or []):
            cid = contract.get("contract_id", f"contract-{i}")
            zf.writestr(f"contracts/{cid}.json", json.dumps(contract, indent=2, default=str))
        if fixture_metadata is not None:
            zf.writestr("fixture.json", json.dumps(fixture_metadata, indent=2, default=str))
        if report_paths:
            for kind, path in report_paths.items():
                p = Path(path)
                if p.is_file():
                    zf.write(p, f"report.{kind}{p.suffix}")
        manifest = {
            "bundle_format": "cl-bundle/1",
            "run_id": record.run_id,
            "reproducibility_hash": record.reproducibility_hash(),
            "verdict": record.verdict,
            "project_name": project_name,
            "includes_fixture_bytes": False,
        }
        zf.writestr("manifest.json", json.dumps(manifest, indent=2))
    return output_path


def inspect_bundle(bundle_path: Path) -> dict[str, Any]:
    """Read a bundle's manifest and validate its shape (safe: metadata only)."""
    bundle_path = Path(bundle_path)
    if not bundle_path.is_file():
        raise ValidationError(f"bundle not found: {bundle_path}")
    with zipfile.ZipFile(bundle_path) as zf:
        names = zf.namelist()
        if "manifest.json" not in names:
            raise ValidationError("bundle is missing manifest.json")
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        if manifest.get("bundle_format") != "cl-bundle/1":
            raise ValidationError(f"unsupported bundle format: {manifest.get('bundle_format')}")
        if "run.json" not in names:
            raise ValidationError("bundle is missing run.json")
    return manifest


def extract_bundle(bundle_path: Path, dest_dir: Path) -> list[Path]:
    """Safely extract a bundle into ``dest_dir`` (untrusted input)."""
    return safe_extract_zip(Path(bundle_path), Path(dest_dir))