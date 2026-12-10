import { useState } from "react";
import { api } from "../api";
import { useFetch, navigate } from "../hooks";
import { Panel, VerdictBadge, Loading, ErrorState, EmptyState } from "../components";

const VERDICTS = ["all", "pass", "regression", "waived", "inconclusive", "error"];

export default function Runs() {
  const [verdict, setVerdict] = useState("all");
  const runs = useFetch(() => api.runs(200), []);

  const all = runs.data || [];
  const filtered = verdict === "all" ? all : all.filter((r) => r.verdict === verdict);

  return (
    <div>
      <header className="page-head">
        <div>
          <h1>Runs</h1>
          <div className="muted">{all.length} run(s) recorded</div>
        </div>
      </header>

      <div className="filter-row">
        {VERDICTS.map((v) => (
          <button
            key={v}
            className={v === verdict ? "chip active" : "chip"}
            onClick={() => setVerdict(v)}
          >
            {v}
          </button>
        ))}
      </div>

      <Panel title={verdict === "all" ? "All runs" : `${verdict} runs`}>
        {runs.loading ? (
          <Loading />
        ) : runs.error ? (
          <ErrorState message={runs.error} />
        ) : filtered.length === 0 ? (
          <EmptyState>No runs match this filter.</EmptyState>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>run</th>
                <th>scenario</th>
                <th>baseline → candidate</th>
                <th>verdict</th>
                <th>summary</th>
                <th>created</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.run_id} onClick={() => navigate(`/runs/${r.run_id}`)} className="clickable">
                  <td className="mono">{r.run_id.slice(0, 12)}…</td>
                  <td>{r.scenario_id}</td>
                  <td className="muted">{r.baseline_version_id} → {r.candidate_version_id}</td>
                  <td><VerdictBadge verdict={r.verdict} /></td>
                  <td className="summary-cell">{r.summary}</td>
                  <td className="muted">{new Date(r.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  );
}