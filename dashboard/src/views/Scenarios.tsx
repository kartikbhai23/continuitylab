import { useState } from "react";
import { api, Scenario } from "../api";
import { useFetch } from "../hooks";
import { Panel, Loading, ErrorState, EmptyState, JsonView } from "../components";

export default function Scenarios() {
  const scenarios = useFetch(() => api.scenarios(), []);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Scenario | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);

  const list = scenarios.data || [];

  const select = async (id: string) => {
    setSelected(id);
    setDetail(null);
    setDetailError(null);
    try {
      setDetail(await api.scenario(id));
    } catch (e) {
      setDetailError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div>
      <header className="page-head">
        <div>
          <h1>Scenarios</h1>
          <div className="muted">Declared gameplay situations to replay across versions</div>
        </div>
      </header>

      <Panel title={`Scenarios (${list.length})`}>
        {scenarios.loading ? (
          <Loading />
        ) : scenarios.error ? (
          <ErrorState message={scenarios.error} />
        ) : list.length === 0 ? (
          <EmptyState>
            No scenarios yet. Scenarios live in <code>scenarios/</code> as <code>cl-scenario/1</code> JSON.
          </EmptyState>
        ) : (
          <table className="table">
            <thead>
              <tr><th>id</th><th>title</th><th>actions</th><th>status</th></tr>
            </thead>
            <tbody>
              {list.map((s) => (
                <tr key={s.scenario_id} className={selected === s.scenario_id ? "selected clickable" : "clickable"} onClick={() => select(s.scenario_id)}>
                  <td className="mono">{s.scenario_id}</td>
                  <td>{s.title}</td>
                  <td>{s.action_count}</td>
                  <td>{s.valid ? <span className="green">valid</span> : <span className="red">invalid</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>

      {selected && (
        <Panel title={`Scenario ${selected}`}>
          {detailError ? (
            <ErrorState message={detailError} />
          ) : !detail ? (
            <Loading />
          ) : (
            <>
              <div className="meta-grid">
                <div className="meta-item"><div className="meta-label muted">title</div><div className="meta-value">{detail.title}</div></div>
                <div className="meta-item"><div className="meta-label muted">fixture</div><div className="meta-value mono">{detail.fixture_id}</div></div>
                <div className="meta-item"><div className="meta-label muted">baseline</div><div className="meta-value">{detail.baseline_version_id}</div></div>
                <div className="meta-item"><div className="meta-label muted">candidate</div><div className="meta-value">{detail.candidate_version_id}</div></div>
                <div className="meta-item"><div className="meta-label muted">contracts</div><div className="meta-value">{detail.contracts.join(", ") || "—"}</div></div>
                <div className="meta-item"><div className="meta-label muted">save/reload check</div><div className="meta-value">{detail.check_save_reload ? "enabled" : "disabled"}</div></div>
              </div>
              {detail.description && <p className="muted">{detail.description}</p>}
              <h3>Actions ({detail.actions.length})</h3>
              <table className="table small">
                <thead><tr><th>#</th><th>action</th><th>params</th><th>label</th></tr></thead>
                <tbody>
                  {detail.actions.map((a, i) => (
                    <tr key={i}>
                      <td>{i}</td>
                      <td className="mono">{a.action_id}</td>
                      <td className="mono muted">{a.params ? JSON.stringify(a.params) : "—"}</td>
                      <td className="muted">{a.label || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {detail.exploration && (
                <>
                  <h3>Exploration limits</h3>
                  <JsonView value={detail.exploration} />
                </>
              )}
            </>
          )}
        </Panel>
      )}
    </div>
  );
}