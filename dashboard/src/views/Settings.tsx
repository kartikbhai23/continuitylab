import { api } from "../api";
import { useFetch } from "../hooks";
import { Panel, Loading, ErrorState, Stat, JobBadge } from "../components";

export default function Settings() {
  const diag = useFetch(() => api.diagnostics(), []);
  const health = useFetch(() => api.health(), []);

  if (diag.loading) return <Loading />;
  if (diag.error) return <ErrorState message={diag.error} />;
  if (!diag.data) return null;

  const d = diag.data;
  const counts = d.counts || {};

  return (
    <div>
      <header className="page-head">
        <div>
          <h1>Settings &amp; Diagnostics</h1>
          <div className="muted">Local-first — everything lives under the project directory</div>
        </div>
      </header>

      <div className="stat-grid">
        <Stat label="Tool version" value={d.tool_version} />
        <Stat label="API status" value={health.data ? health.data.status : "…"} />
        <Stat label="Versions" value={counts.versions ?? "—"} />
        <Stat label="Fixtures" value={counts.fixtures ?? "—"} />
        <Stat label="Scenarios" value={counts.scenarios ?? "—"} />
        <Stat label="Contracts" value={counts.contracts ?? "—"} />
        <Stat label="Runs" value={counts.runs ?? "—"} />
      </div>

      <Panel title="Project directory">
        <div className="mono path">{d.project_dir}</div>
      </Panel>

      <Panel title="Storage paths">
        <table className="table small">
          <thead><tr><th>store</th><th>path</th></tr></thead>
          <tbody>
            {Object.entries(d.paths || {}).map(([name, path]) => (
              <tr key={name}>
                <td>{name}</td>
                <td className="mono muted">{path}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>

      <Panel title={`Recent jobs (${(d.jobs || []).length})`}>
        {(d.jobs || []).length === 0 ? (
          <div className="muted">No jobs recorded.</div>
        ) : (
          <table className="table small">
            <thead><tr><th>job</th><th>kind</th><th>status</th><th>created</th></tr></thead>
            <tbody>
              {(d.jobs || []).map((j) => (
                <tr key={j.job_id}>
                  <td className="mono">{j.job_id.slice(0, 12)}…</td>
                  <td>{j.kind}</td>
                  <td><JobBadge status={j.status} /></td>
                  <td className="muted">{new Date(j.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>

      <Panel title="About">
        <p className="muted">
          ContinuityLab is a local-first, cross-version gameplay compatibility laboratory.
          It detects behavioural regressions introduced by game updates by running equivalent
          semantic gameplay actions against baseline and candidate versions and comparing them
          against declared behavioural contracts. All data stays on this machine; the API binds
          to 127.0.0.1 only.
        </p>
      </Panel>
    </div>
  );
}