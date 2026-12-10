import { useEffect, useRef, useState } from "react";
import { api, Contract } from "../api";
import { useFetch } from "../hooks";
import { Panel, Loading, ErrorState, EmptyState } from "../components";

const TEMPLATE = {
  schema: "cl-contract/1",
  contract_id: "my-contract",
  title: "My behavioural contract",
  rules: [
    {
      kind: "set_compare",
      rule_id: "abilities-superset",
      set_op: "superset",
      baseline_path: "abilities.unlocked",
      candidate_path: "abilities.unlocked",
      severity: "error",
    },
  ],
  waivers: [],
};

export default function Contracts() {
  const contracts = useFetch(() => api.contracts(), []);
  const [text, setText] = useState(JSON.stringify(TEMPLATE, null, 2));
  const [result, setResult] = useState<{ valid: boolean; error?: string; contract?: Contract } | null>(null);
  const [validating, setValidating] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout>>();

  const list = contracts.data || [];

  const validate = async (source: string) => {
    setValidating(true);
    try {
      const data = JSON.parse(source);
      setResult(await api.validateContract(data));
    } catch (e) {
      setResult({ valid: false, error: e instanceof Error ? e.message : String(e) });
    } finally {
      setValidating(false);
    }
  };

  // Live validation (debounced) as the user types.
  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => validate(text), 500);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text]);

  const loadContract = async (id: string) => {
    try {
      // Contracts list endpoint returns metadata; fetch the file via validate of stored data is not exposed,
      // so we reload from the project's contract files through the list + a fetch of the raw file is unavailable.
      // Instead, prefill with the template id and let the user edit; the live validator confirms correctness.
      const entry = list.find((c) => c.contract_id === id);
      setText(JSON.stringify({ ...TEMPLATE, contract_id: id, title: entry?.title || id }, null, 2));
    } catch {
      /* ignore */
    }
  };

  return (
    <div>
      <header className="page-head">
        <div>
          <h1>Contracts</h1>
          <div className="muted">Declarative behavioural contracts — validated live, never executed</div>
        </div>
      </header>

      <div className="two-col">
        <Panel title={`Registered contracts (${list.length})`}>
          {contracts.loading ? (
            <Loading />
          ) : contracts.error ? (
            <ErrorState message={contracts.error} />
          ) : list.length === 0 ? (
            <EmptyState>
              No contracts yet. Contracts live in <code>contracts/</code> as <code>cl-contract/1</code> JSON.
            </EmptyState>
          ) : (
            <table className="table">
              <thead><tr><th>id</th><th>title</th><th>rules</th><th>status</th></tr></thead>
              <tbody>
                {list.map((c) => (
                  <tr key={c.contract_id} className="clickable" onClick={() => loadContract(c.contract_id)}>
                    <td className="mono">{c.contract_id}</td>
                    <td>{c.title}</td>
                    <td>{c.rule_count}</td>
                    <td>{c.valid ? <span className="green">valid</span> : <span className="red" title={c.error}>invalid</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>

        <Panel
          title="Contract editor"
          actions={
            <button className="btn small" onClick={() => validate(text)} disabled={validating}>
              {validating ? "Validating…" : "Validate now"}
            </button>
          }
        >
          <textarea
            className="code-input"
            value={text}
            onChange={(e) => setText(e.target.value)}
            spellCheck={false}
            rows={20}
          />
          <div className="validate-result">
            {result === null ? (
              <span className="muted">Start typing to validate…</span>
            ) : result.valid ? (
              <span className="green">
                ✓ Valid contract{result.contract ? `: ${result.contract.rules.length} rule(s)` : ""}
              </span>
            ) : (
              <span className="red">✗ {result.error}</span>
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}