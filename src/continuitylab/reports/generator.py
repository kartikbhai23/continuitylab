"""Report generation: Markdown, JSON and self-contained HTML reports plus
export bundles for regression evidence.

Reports are generated from persisted :class:`RunRecord` data only — never from
live state — so they are reproducible artifacts.
"""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from ..core.models import RunRecord

VERDICT_LABELS = {
    "pass": ("PASS", "#1a7f37"),
    "regression": ("REGRESSION DETECTED", "#b91c1c"),
    "waived": ("PASS (WAIVED CHANGES)", "#92400e"),
    "inconclusive": ("INCONCLUSIVE", "#6b7280"),
    "error": ("ERROR", "#b91c1c"),
}

STATUS_LABELS = {
    "pass": ("pass", "#1a7f37"),
    "violated": ("violated", "#b91c1c"),
    "waived": ("waived", "#92400e"),
    "not_applicable": ("n/a", "#6b7280"),
}


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def generate_json(record: RunRecord, *, project_name: str = "") -> dict[str, Any]:
    data = record.model_dump(mode="json")
    data["project_name"] = project_name
    data["tool"] = "ContinuityLab"
    return data


def generate_markdown(record: RunRecord, *, project_name: str = "") -> str:
    label, _ = VERDICT_LABELS.get(record.verdict, (record.verdict, "#000"))
    lines: list[str] = []
    lines.append(f"# Compatibility report — {label}")
    lines.append("")
    if project_name:
        lines.append(f"**Project:** {project_name}  ")
    lines.append(f"**Scenario:** `{record.scenario_id}`  ")
    lines.append(
        f"**Versions:** `{record.baseline_version_id}` (baseline) → "
        f"`{record.candidate_version_id}` (candidate)  "
    )
    lines.append(f"**Fixture:** `{record.fixture_id}` (sha256 `{record.fixture_hash[:16]}…`)  ")
    lines.append(f"**Run:** `{record.run_id}` at {record.created_at}  ")
    lines.append(f"**Tool version:** {record.tool_version}  ")
    lines.append(f"**Reproducibility hash:** `{record.reproducibility_hash()}`")
    lines.append("")
    if record.summary:
        lines.append(f"**Summary:** {record.summary}")
        lines.append("")

    # Contract results
    if record.contract_results:
        lines.append("## Contract results")
        lines.append("")
        for result in record.contract_results:
            lines.append(f"### {result['contract_id']} — `{result['overall']}`")
            lines.append("")
            lines.append("| Rule | Kind | Severity | Status | Details |")
            lines.append("|---|---|---|---|---|")
            for v in result["verdicts"]:
                details = "; ".join(v.get("details", [])) or "—"
                binding = f" (binding: `{json.dumps(v['binding'], sort_keys=True)}`)" if v.get("binding") else ""
                waiver = f" — waived by `{v['waiver_id']}`" if v.get("waiver_id") else ""
                lines.append(
                    f"| `{v['rule_id']}` | {v['kind']} | {v['severity']} | "
                    f"**{v['status']}**{waiver} | {_md_escape(details)}{binding} |"
                )
            lines.append("")

    # First divergence
    if record.first_divergence:
        d = record.first_divergence
        lines.append("## First meaningful divergence")
        lines.append("")
        lines.append(
            f"- **Step:** {d['step_index']} (action `{d['action_id']}`)  "
        )
        lines.append(f"- **Reason:** {d['reason']}  ")
        lines.append(f"- **Detail:** {d.get('detail', '')}  ")
        lines.append(
            f"- **State hashes:** baseline `{d.get('baseline_state_hash', '')[:16]}…` vs "
            f"candidate `{d.get('candidate_state_hash', '')[:16]}…`"
        )
        lines.append("")

    # Steps
    if record.steps:
        lines.append("## Action steps")
        lines.append("")
        lines.append("| # | Action | Baseline hash | Candidate hash | Diverged | Errors |")
        lines.append("|---|---|---|---|---|---|")
        for s in record.steps:
            errors = []
            if s.baseline_error:
                errors.append(f"baseline: {s.baseline_error}")
            if s.candidate_error:
                errors.append(f"candidate: {s.candidate_error}")
            lines.append(
                f"| {s.index} | `{s.action.action_id}` | "
                f"`{(s.baseline_state_hash or '')[:12]}…` | "
                f"`{(s.candidate_state_hash or '')[:12]}…` | "
                f"{'yes' if s.diverged else 'no'} | "
                f"{_md_escape('; '.join(errors)) or '—'} |"
            )
        lines.append("")

    # Save/reload
    save_reload = record.reproducibility.get("save_reload")
    if save_reload:
        lines.append("## Save/reload consistency")
        lines.append("")
        for side, outcome in save_reload.items():
            lines.append(f"- **{side}:** {outcome.get('status')} — {outcome.get('error', '')}")
        lines.append("")

    # Migration
    migration = record.reproducibility.get("migration")
    if migration:
        lines.append("## Save migration (candidate)")
        lines.append("")
        lines.append("```json")
        lines.append(json.dumps(migration, indent=2, default=str))
        lines.append("```")
        lines.append("")

    # Minimised reproduction
    minimisation = record.reproducibility.get("minimisation")
    if minimisation:
        lines.append("## Minimised reproduction")
        lines.append("")
        seq = minimisation.get("minimised_sequence", [])
        ids = " → ".join(a.get("action_id", "?") for a in seq)
        lines.append(f"**Sequence:** {ids or '(empty)'}")
        lines.append("")
        lines.append(f"*{minimisation.get('label', '')}* — "
                     f"reproduced: {'yes' if minimisation.get('reproduced') else 'no'}, "
                     f"fresh-run validations: {minimisation.get('runs_performed', '?')}, "
                     f"dependency-invalid candidates skipped: "
                     f"{minimisation.get('invalid_candidates', 0)}.")
        lines.append("")

    lines.append("---")
    lines.append(
        "*Generated by ContinuityLab. Verdicts reflect declared behavioural "
        "contracts at report time; waived changes were explicitly approved. "
        "See `docs/BEHAVIOUR_CONTRACTS.md` for contract semantics.*"
    )
    return "\n".join(lines) + "\n"


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def generate_html(record: RunRecord, *, project_name: str = "") -> str:
    label, color = VERDICT_LABELS.get(record.verdict, (record.verdict, "#000"))
    parts: list[str] = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="en"><head><meta charset="utf-8">')
    parts.append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">")
    parts.append(f"<title>ContinuityLab report — {esc(record.run_id)}</title>")
    parts.append("<style>")
    parts.append("""
    :root { color-scheme: light dark; }
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f6f7f9; color: #1a1d23; }
    .wrap { max-width: 960px; margin: 0 auto; padding: 24px 16px 64px; }
    h1 { font-size: 1.5rem; margin: 0 0 4px; }
    h2 { font-size: 1.1rem; margin: 28px 0 8px; border-bottom: 1px solid #d7dbe0; padding-bottom: 4px; }
    .banner { padding: 14px 18px; border-radius: 10px; color: #fff; font-weight: 700; font-size: 1.15rem; margin: 12px 0 20px; }
    .meta { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 8px 24px; font-size: 0.9rem; color: #3d434d; }
    .meta code { font-size: 0.85rem; }
    table { border-collapse: collapse; width: 100%; font-size: 0.88rem; margin: 8px 0; }
    th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid #e3e6ea; vertical-align: top; }
    th { color: #57606a; font-weight: 600; }
    .pill { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; color: #fff; }
    .detail { color: #57606a; font-size: 0.85rem; }
    pre { background: #eef0f3; padding: 10px; border-radius: 8px; overflow-x: auto; font-size: 0.82rem; }
    footer { margin-top: 40px; font-size: 0.8rem; color: #6b7280; }
    @media (prefers-color-scheme: dark) {
      body { background: #14161a; color: #e6e8eb; }
      h2 { border-color: #2d3138; }
      th, td { border-color: #262a30; }
      pre { background: #1e2126; }
      .meta { color: #aab2bd; }
      .detail { color: #9aa3ae; }
    }
    """)
    parts.append("</style></head><body><div class=\"wrap\">")
    parts.append(f"<h1>Compatibility report — {esc(record.scenario_id)}</h1>")
    parts.append(
        f"<div class=\"banner\" style=\"background:{color}\">{esc(label)}</div>"
    )
    parts.append("<div class=\"meta\">")
    if project_name:
        parts.append(f"<div><strong>Project:</strong> {esc(project_name)}</div>")
    parts.append(f"<div><strong>Run:</strong> <code>{esc(record.run_id)}</code></div>")
    parts.append(f"<div><strong>Created:</strong> {esc(record.created_at)}</div>")
    parts.append(
        f"<div><strong>Versions:</strong> <code>{esc(record.baseline_version_id)}</code> → "
        f"<code>{esc(record.candidate_version_id)}</code></div>"
    )
    parts.append(
        f"<div><strong>Fixture:</strong> <code>{esc(record.fixture_id)}</code> "
        f"(sha256 <code>{esc(record.fixture_hash[:16])}…</code>)</div>"
    )
    parts.append(f"<div><strong>Tool:</strong> ContinuityLab {esc(record.tool_version)}</div>")
    parts.append(
        f"<div><strong>Reproducibility hash:</strong> <code>{esc(record.reproducibility_hash())}</code></div>"
    )
    parts.append("</div>")
    if record.summary:
        parts.append(f"<p><strong>Summary:</strong> {esc(record.summary)}</p>")

    if record.contract_results:
        parts.append("<h2>Contract results</h2>")
        for result in record.contract_results:
            parts.append(f"<h3 style=\"margin:16px 0 4px\">{esc(result['contract_id'])}</h3>")
            parts.append("<table><thead><tr><th>Rule</th><th>Kind</th><th>Severity</th>"
                         "<th>Status</th><th>Details</th></tr></thead><tbody>")
            for v in result["verdicts"]:
                status_label, status_color = STATUS_LABELS.get(
                    v["status"], (v["status"], "#000")
                )
                details = "<br>".join(esc(d) for d in v.get("details", [])) or "—"
                if v.get("binding"):
                    details += f"<br><span class=\"detail\">binding: {esc(json.dumps(v['binding'], sort_keys=True))}</span>"
                if v.get("waiver_id"):
                    details += f"<br><span class=\"detail\">waived by {esc(v['waiver_id'])}</span>"
                parts.append(
                    f"<tr><td><code>{esc(v['rule_id'])}</code></td><td>{esc(v['kind'])}</td>"
                    f"<td>{esc(v['severity'])}</td>"
                    f"<td><span class=\"pill\" style=\"background:{status_color}\">{esc(status_label)}</span></td>"
                    f"<td class=\"detail\">{details}</td></tr>"
                )
            parts.append("</tbody></table>")

    if record.first_divergence:
        d = record.first_divergence
        parts.append("<h2>First meaningful divergence</h2>")
        parts.append(
            f"<p>Step <strong>{esc(d['step_index'])}</strong> (action "
            f"<code>{esc(d['action_id'])}</code>) — reason: <strong>{esc(d['reason'])}</strong>.<br>"
            f"<span class=\"detail\">{esc(d.get('detail', ''))}</span></p>"
        )

    if record.steps:
        parts.append("<h2>Action steps</h2>")
        parts.append("<table><thead><tr><th>#</th><th>Action</th><th>Baseline hash</th>"
                     "<th>Candidate hash</th><th>Diverged</th><th>Errors</th></tr></thead><tbody>")
        for s in record.steps:
            errors = []
            if s.baseline_error:
                errors.append(f"baseline: {s.baseline_error}")
            if s.candidate_error:
                errors.append(f"candidate: {s.candidate_error}")
            parts.append(
                f"<tr><td>{esc(s.index)}</td><td><code>{esc(s.action.action_id)}</code></td>"
                f"<td><code>{esc((s.baseline_state_hash or '')[:12])}…</code></td>"
                f"<td><code>{esc((s.candidate_state_hash or '')[:12])}…</code></td>"
                f"<td>{'yes' if s.diverged else 'no'}</td>"
                f"<td class=\"detail\">{esc('; '.join(errors)) or '—'}</td></tr>"
            )
        parts.append("</tbody></table>")

    save_reload = record.reproducibility.get("save_reload")
    if save_reload:
        parts.append("<h2>Save/reload consistency</h2><ul>")
        for side, outcome in save_reload.items():
            parts.append(
                f"<li><strong>{esc(side)}:</strong> {esc(outcome.get('status'))} "
                f"<span class=\"detail\">{esc(outcome.get('error', ''))}</span></li>"
            )
        parts.append("</ul>")

    migration = record.reproducibility.get("migration")
    if migration:
        parts.append("<h2>Save migration (candidate)</h2>")
        parts.append(f"<pre>{esc(json.dumps(migration, indent=2, default=str))}</pre>")

    minimisation = record.reproducibility.get("minimisation")
    if minimisation:
        seq = minimisation.get("minimised_sequence", [])
        ids = " → ".join(a.get("action_id", "?") for a in seq) or "(empty)"
        parts.append("<h2>Minimised reproduction</h2>")
        parts.append(f"<p><strong>Sequence:</strong> {esc(ids)}</p>")
        parts.append(
            f"<p class=\"detail\"><em>{esc(minimisation.get('label', ''))}</em> — "
            f"reproduced: {'yes' if minimisation.get('reproduced') else 'no'}, "
            f"fresh-run validations: {esc(minimisation.get('runs_performed', '?'))}, "
            f"dependency-invalid candidates skipped: "
            f"{esc(minimisation.get('invalid_candidates', 0))}.</p>"
        )

    parts.append(
        "<footer>Generated by ContinuityLab. Verdicts reflect declared behavioural "
        "contracts at report time; waived changes were explicitly approved.</footer>"
    )
    parts.append("</div></body></html>")
    return "\n".join(parts)


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def write_reports(
    record: RunRecord,
    output_dir: Path,
    *,
    project_name: str = "",
) -> dict[str, Path]:
    """Write markdown + json + html reports; returns path mapping."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "markdown": output_dir / f"{record.run_id}.report.md",
        "json": output_dir / f"{record.run_id}.report.json",
        "html": output_dir / f"{record.run_id}.report.html",
    }
    paths["markdown"].write_text(generate_markdown(record, project_name=project_name), encoding="utf-8")
    paths["json"].write_text(
        json.dumps(generate_json(record, project_name=project_name), indent=2, default=str),
        encoding="utf-8",
    )
    paths["html"].write_text(generate_html(record, project_name=project_name), encoding="utf-8")
    return paths