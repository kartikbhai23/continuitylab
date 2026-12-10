import { useState } from "react";
import { api } from "../api";
import { useFetch } from "../hooks";
import { Panel, Loading, ErrorState, EmptyState } from "../components";

function parsePairs(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of text.split(",")) {
    const trimmed = part.trim();
    if (!trimmed) continue;
    const idx = trimmed.indexOf("=");
    if (idx > 0) out[trimmed.slice(0, idx).trim()] = trimmed.slice(idx + 1).trim();
  }
  return out;
}

export default function Versions() {
  const versions = useFetch(() => api.versions(), []);
  const [form, setForm] = useState({
    version_id: "", game_id: "", label: "", adapter: "godot",
    command: "", env: "", metadata: "",
  });
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const list = versions.data || [];

  const submit = async () => {
    setSaving(true);
    setMsg(null);
    try {
      const command = form.command.split(/\s+/).map((s) => s.trim()).filter(Boolean);
      const env = parsePairs(form.env);
      const metadata = parsePairs(form.metadata);
      await api.addVersion({
        version_id: form.version_id,
        game_id: form.game_id,
        label: form.label || form.version_id,
        adapter: form.adapter,
        command,
        env,
        metadata,
      });
      setMsg({ ok: true, text: `Added ${form.version_id}` });
      setForm({ version_id: "", game_id: "", label: "", adapter: "godot", command: "", env: "", metadata: "" });
      versions.reload();
    } catch (e) {
      setMsg({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id: string) => {
    if (!confirm(`Remove version ${id}?`)) return;
    try {
      await api.removeVersion(id);
      versions.reload();
    } catch (e) {
      setMsg({ ok: false, text: e instanceof Error ? e.message : String(e) });
    }
  };

  return (
    <div>
      <header className="page-head">
        <div>
          <h1>Versions</h1>
          <div className="muted">Registered game builds under test</div>
        </div>
      </header>

      <Panel title="Add version">
        <div className="form-grid">
          <label>Version ID
            <input value={form.version_id} onChange={(e) => setForm({ ...form, version_id: e.target.value })} placeholder="game-1.1" />
          </label>
          <label>Game ID
            <input value={form.game_id} onChange={(e) => setForm({ ...form, game_id: e.target.value })} placeholder="echoes-of-outpost-7" />
          </label>
          <label>Label
            <input value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} placeholder="v1.1" />
          </label>
          <label>Adapter
            <select value={form.adapter} onChange={(e) => setForm({ ...form, adapter: e.target.value })}>
              <option value="godot">godot</option>
              <option value="mock">mock</option>
            </select>
          </label>
          <label className="wide">Launch command (space-separated)
            <input value={form.command} onChange={(e) => setForm({ ...form, command: e.target.value })} placeholder="/path/to/godot --headless --path /path/to/game --" />
          </label>
          <label className="wide">Env (KEY=VALUE, comma-separated)
            <input value={form.env} onChange={(e) => setForm({ ...form, env: e.target.value })} placeholder="CL_MODE=adapter" />
          </label>
          <label className="wide">Metadata (KEY=VALUE, comma-separated)
            <input value={form.metadata} onChange={(e) => setForm({ ...form, metadata: e.target.value })} placeholder="mock_regressions=false" />
          </label>
        </div>
        <div className="form-actions">
          <button className="btn primary" disabled={saving || !form.version_id || !form.game_id || !form.command} onClick={submit}>
            {saving ? "Adding…" : "Add version"}
          </button>
          {msg && <span className={msg.ok ? "green" : "red"}>{msg.text}</span>}
        </div>
      </Panel>

      <Panel title={`Registered versions (${list.length})`}>
        {versions.loading ? (
          <Loading />
        ) : versions.error ? (
          <ErrorState message={versions.error} />
        ) : list.length === 0 ? (
          <EmptyState>No versions registered.</EmptyState>
        ) : (
          <table className="table">
            <thead>
              <tr><th>version</th><th>game</th><th>label</th><th>adapter</th><th>command</th><th>metadata</th><th></th></tr>
            </thead>
            <tbody>
              {list.map((v) => (
                <tr key={v.version_id}>
                  <td className="mono">{v.version_id}</td>
                  <td>{v.game_id}</td>
                  <td>{v.label}</td>
                  <td>{v.adapter}</td>
                  <td className="mono muted summary-cell">{v.launch.command.join(" ")}</td>
                  <td className="muted">{Object.entries(v.metadata).map(([k, val]) => `${k}=${val}`).join(", ") || "—"}</td>
                  <td><button className="btn danger small" onClick={() => remove(v.version_id)}>remove</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Panel>
    </div>
  );
}