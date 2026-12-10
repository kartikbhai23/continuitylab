import { useState } from "react";
import { api, ExplorationResult } from "../api";
import { useFetch, useJob } from "../hooks";
import { Panel, EmptyState, JobBadge } from "../components";

const OUTCOME_CLASS: Record<string, string> = {
  complete: "green",
  partial_limit: "yellow",
  partial_timeout: "yellow",
  failed: "red",
  non_reproducible: "red",
};

export default function Explore() {
  const scenarios = useFetch(() => api.scenarios(), []);
  const [scenarioId, setScenarioId] = useState("");
  const [jobId, setJobId] = useState<string | null>(null);
  const [launchError, setLaunchError] = useState<string | null>(null);
  const { job, error: jobError } = useJob(jobId);

  const list = scenarios.data || [];
  const result = (job?.result || null) as ExplorationResult | null;

  const start = async () => {
    setLaunchError(null);
    try {
      const res = await api.explore({ scenario_id: scenarioId });
      setJobId(res.job_id);
    } catch (e) {
      setLaunchError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div>
      <header className="page-head">
        <div>
          <h1>Exploration</h1>
          <div className="muted">Bounded traversal of the action space against declared contracts</div>
        </div>
      </header>

      <Panel title="Launch exploration">
        <div className="form-row">
          <label>Scenario
            <select value={scenarioId} onChange={(e) => setScenarioId(e.target.value)}>
              <option value="">— select —</option>
              {list.map((s) => (
                <option key={s.scenario_id} value={s.scenario_id}>{s.scenario_id}</option>
              ))}
            </select>
          </label>
          <button className="btn primary" disabled={!scenarioId || job?.status === "running" || job?.status === "queued"} onClick={start}>
            Start exploration
          </button>
        </div>
        {launchError && <div className="red">{launchError}</div>}
        {jobError && <div className="red">Job error: {jobError}</div>}
      </Panel>

      {job && (
        <Panel title="Job progress">
          <div className="job-head">
            <JobBadge status={job.status} />
            <span className="muted mono">{job.job_id}</span>
          </div>
          {job.events && job.events.length > 0 && (
            <div className="event-log">
              {job.events.slice(-40).map((ev, i) => (
                <div key={i} className="event-line">
                  <span className="mono">{ev.event}</span>
                  {ev.data && Object.keys(ev.data).length > 0 && (
                    <span className="muted"> {JSON.stringify(ev.data)}</span>
                  )}
                </div>
              ))}
            </div>
          )}
          {job.status === "failed" && job.error && <div className="red">{job.error}</div>}
        </Panel>
      )}

      {result && (
        <>
          <Panel title="Exploration result">
            <div className="meta-grid">
              <div className="meta-item">
                <div className="meta-label muted">outcome</div>
                <div className="meta-value"><span className={OUTCOME_CLASS[result.outcome] || ""}>{result.outcome}</span></div>
              </div>
              <div className="meta-item"><div className="meta-label muted">states explored</div><div className="meta-value">{result.states_explored}</div></div>
              <div className="meta-item"><div className="meta-label muted">max depth</div><div className="meta-value">{result.max_depth_reached}</div></div>
              <div className="meta-item"><div className="meta-label muted">duration</div><div className="meta-value">{result.duration_seconds.toFixed(2)}s</div></div>
              <div className="meta-item"><div className="meta-label muted">seed</div><div className="meta-value">{result.seed}</div></div>
              <div className="meta-item"><div className="meta-label muted">conclusive</div><div className="meta-value">{result.is_conclusive ? "yes" : "no"}</div></div>
            </div>
            {result.error && <div className="muted">note: {result.error}</div>}
            {!result.is_conclusive && (
              <div className="warn-box">
                Exploration did not complete. Absence of findings is <strong>not</strong> proof of
                absence of regressions.
              </div>
            )}
          </Panel>

          <Panel title={`Violations (${result.violations.length})`}>
            {result.violations.length === 0 ? (
              <EmptyState>No contract violations found{result.is_conclusive ? "" : " within the explored bounds"}.</EmptyState>
            ) : (
              <table className="table">
                <thead><tr><th>contract</th><th>rule</th><th>severity</th><th>sequence</th><th>depth</th></tr></thead>
                <tbody>
                  {result.violations.map((v, i) => (
                    <tr key={i}>
                      <td className="mono">{v.contract_id}</td>
                      <td className="mono">{v.rule_id}</td>
                      <td>{v.severity}</td>
                      <td className="mono muted">{v.sequence.map((a) => a.action_id).join(" → ") || "(root)"}</td>
                      <td>{v.depth}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Panel>

          {result.execution_divergences.length > 0 && (
            <Panel title={`Execution divergences (${result.execution_divergences.length})`}>
              <div className="muted">
                Actions that failed on exactly one side — recorded for inspection, not counted as
                contract regressions.
              </div>
            </Panel>
          )}
        </>
      )}

      {!job && !result && list.length === 0 && !scenarios.loading && (
        <EmptyState>No scenarios available. Create a scenario to explore.</EmptyState>
      )}
    </div>
  );
}