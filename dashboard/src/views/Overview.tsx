import { api } from "../api";
import { useFetch, navigate } from "../hooks";
import { Panel, Stat, VerdictBadge, Loading, ErrorState, EmptyState } from "../components";

export default function Overview() {
  const project = useFetch(() => api.project(), []);
  const diag = useFetch(() => api.diagnostics(), []);
  const runs = useFetch(() => api.runs(8), []);

  if (project.loading || diag.loading) return <Loading />;
  if (project.error) return <ErrorState message={project.error} />;
  if (!project.data) return null;

  const counts = diag.data?.counts || {};
  const recent = runs.data || [];

  return (
    <div>
      <header className="page-head">
        <div>
          <h1>{project.data.name}</h1>
          <div className="muted">
            project {project.data.project_id} · {project.data.versions.length} version(s)
          </div>
        </div>
        <div className="page-actions">
          <button className="btn" onClick={() => navigate("/runs")}>View runs</button>
          <button className="btn primary" onClick={() => navigate("/explore")}>Explore</button>
        </div>
      </header>

      <div className="stat-grid">
        <Stat label="Versions" value={counts.versions ?? project.data.versions.length} />
        <Stat label="Fixtures" value={counts.fixtures ?? "—"} />
        <Stat label="Scenarios" value={counts.scenarios ?? "—"} />
        <Stat label="Contracts" value={counts.contracts ?? "—"} />
        <Stat label="Runs" value={counts.runs ?? "—"} />
      </div>

      <Panel
        title="Recent runs"
        actions={<a className="link" href="#/runs">all runs →</a>}
      >
        {runs.loading ? (
          <Loading />
        ) : runs.error ? (
          <ErrorState message={runs.error} />
        ) : recent.length === 0 ? (
          <EmptyState>
            No runs yet. Create a scenario and run it, or explore an action space.
          </EmptyState>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>run</th>
                <th>scenario</th>
                <th>candidate</th>
                <th>verdict</th>
                <th>created</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((r) => (
                <tr key={r.run_id} onClick={() => navigate(`/runs/${r.run_id}`)} className="clickable">
                  <td className="mono">{r.run_id.slice(0, 12)}…</td>
                  <td>{r.scenario_id}</td>
                  <td>{r.candidate_version_id}</td>
                  <td><VerdictBadge verdict={r.verdict} /></td>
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