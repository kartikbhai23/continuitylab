import { useState } from "react";
import { api } from "../api";
import { useFetch } from "../hooks";
import { Panel, Loading, ErrorState, EmptyState, JsonView } from "../components";

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export default function Fixtures() {
  const fixtures = useFetch(() => api.fixtures(), []);
  const versions = useFetch(() => api.versions(), []);
  const [selected, setSelected] = useState<string | null>(null);
  const [history, setHistory] = useState<unknown[] | null>(null);
  const [importForm, setImportForm] = useState({
    path: "", fixture_id: "", game_version_id: "", schema_version: "1",
    description: "", tags: "",
  });
  const [importMsg, setImportMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [importing, setImporting] = useState(false);

  const list = fixtures.data || [];
  const selectedFixture = list.find((f) => f.fixture_id === selected) || null;

  const loadHistory = async (id: string) => {
    setSelected(id);
    setHistory(null);
    try {
      setHistory(await api.fixtureHistory(id));
    } catch {
      setHistory([]);
    }
  };

  const submitImport = async () => {
    setImporting(true);
    setImportMsg(null);
    try {
      const rec = await api.importFixture({
        path: importForm.path,
        fixture_id: importForm.fixture_id,
        game_version_id: importForm.game_version_id,
        schema_version: importForm.schema_version,
        description: importForm.description,
        tags: importForm.tags.split(",").map((t) => t.trim()).filter(Boolean),
      });
      setImportMsg({ ok: true, text: `Imported ${rec.fixture_id} (${rec.sha256.slice(0, 12)}…)` });
      fixtures.reload();
    } catch (e) {
      setImportMsg({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setImporting(false);
    }
  };

  return (
    <div>
      <header className="page-head">
        <div>
          <h1>Save Museum</h1>
          <div className="muted">Immutable, hash-verified gameplay fixtures</div>
        </div>
      </header>

      <Panel title="Import fixture">
        <div className="form-grid">
          <label>Source path (server)
            <input value={importForm.path} onChange={(e) => setImportForm({ ...importForm, path: e.target.value })} placeholder="/path/to/save.bin or .zip" />
          </label>
          <label>Fixture ID
            <input value={importForm.fixture_id} onChange={(e) => setImportForm({ ...importForm, fixture_id: e.target.value })} placeholder="save-001" />
          </label>
          <label>Game version
            <select value={importForm.game_version_id} onChange={(e) => setImportForm({ ...importForm, game_version_id: e.target.value })}>
              <option value="">— select —</option>
              {(versions.data || []).map((v) => (
                <option key={v.version_id} value={v.version_id}>{v.version_id}</option>
              ))}
            </select>
          </label>
          <label>Save schema
            <input value={importForm.schema_version} onChange={(e) => setImportForm({ ...importForm, schema_version: e.target.value })} />
          </label>
          <label className="wide">Description
            <input value={importForm.description} onChange={(e) => setImportForm({ ...importForm, description: e.target.value })} />
          </label>
          <label className="wide">Tags (comma-separated)
            <input value={importForm.tags} onChange={(e) => setImportForm({ ...importForm, tags: e.target.value })} />
          </label>
        </div>
        <div className="form-actions">
          <button className="btn primary" disabled={importing || !importForm.path || !importForm.fixture_id || !importForm.game_version_id} onClick={submitImport}>
            {importing ? "Importing…" : "Import"}
          </button>
          {importMsg && <span className={importMsg.ok ? "green" : "red"}>{importMsg.text}</span>}
        </div>
      </Panel>

      <Panel title={`Fixtures (${list.length})`}>
        {fixtures.loading ? (
          <Loading />
        ) : fixtures.error ? (
          <ErrorState message={fixtures.error} />
        ) : list.length === 0 ? (
          <EmptyState>No fixtures yet. Import a save above.</EmptyState>
        ) : (
          <table className="table">
            <thead>
              <tr><th>id</th><th>version</th><th>schema</th><th>sha256</th><th>size</th><th>tags</th><th>created</th></tr>
            </thead>
            <tbody>
              {list.map((f) => (
                <tr key={f.fixture_id} className={selected === f.fixture_id ? "selected clickable" : "clickable"} onClick={() => loadHistory(f.fixture_id)}>
                  <td className="mono">{f.fixture_id}</td>
                  <td>{f.game_version_id}</td>
                  <td>{f.schema_version || "—"}</td>
                  <td className="mono muted">{f.sha256.slice(0, 12)}…</td>
                  <td>{formatBytes(f.size_bytes)}</td>
                  <td>{f.tags.join(", ") || "—"}</td>
                  <td className="muted">{new Date(f.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>

      {selectedFixture && (
        <Panel title={`Fixture ${selectedFixture.fixture_id}`}>
          <JsonView value={selectedFixture} />
          <h3>Access history</h3>
          {history === null ? (
            <Loading />
          ) : history.length === 0 ? (
            <div className="muted">No recorded accesses.</div>
          ) : (
            <JsonView value={history} />
          )}
        </Panel>
      )}
    </div>
  );
}