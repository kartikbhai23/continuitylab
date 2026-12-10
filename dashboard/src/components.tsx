import { ReactNode } from "react";

// -- badges ------------------------------------------------------------------

const VERDICT_CLASS: Record<string, string> = {
  pass: "badge green",
  waived: "badge yellow",
  regression: "badge red",
  inconclusive: "badge gray",
  error: "badge red",
};

export function VerdictBadge({ verdict }: { verdict: string }) {
  return <span className={VERDICT_CLASS[verdict] || "badge gray"}>{verdict}</span>;
}

const JOB_CLASS: Record<string, string> = {
  queued: "badge gray",
  running: "badge blue",
  succeeded: "badge green",
  failed: "badge red",
  cancelled: "badge yellow",
};

export function JobBadge({ status }: { status: string }) {
  return <span className={JOB_CLASS[status] || "badge gray"}>{status}</span>;
}

// -- states ------------------------------------------------------------------

export function Loading({ label = "Loading…" }: { label?: string }) {
  return <div className="muted">{label}</div>;
}

export function ErrorState({ message }: { message: string }) {
  return <div className="error-box">Error: {message}</div>;
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <div className="empty muted">{children}</div>;
}

// -- layout ------------------------------------------------------------------

export function Panel({
  title,
  actions,
  children,
}: {
  title?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="panel">
      {(title || actions) && (
        <header className="panel-head">
          <h2>{title}</h2>
          <div className="panel-actions">{actions}</div>
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="stat">
      <div className="stat-value">{value}</div>
      <div className="stat-label muted">{label}</div>
    </div>
  );
}

// -- JSON --------------------------------------------------------------------

export function JsonView({ value }: { value: unknown }) {
  return <pre className="json">{JSON.stringify(value, null, 2)}</pre>;
}

// -- side-by-side diff -------------------------------------------------------

function flatten(obj: unknown, prefix = ""): Record<string, string> {
  const out: Record<string, string> = {};
  const walk = (v: unknown, p: string) => {
    if (v !== null && typeof v === "object" && !Array.isArray(v)) {
      for (const [k, val] of Object.entries(v as Record<string, unknown>)) {
        walk(val, p ? `${p}.${k}` : k);
      }
    } else if (Array.isArray(v)) {
      out[p] = JSON.stringify(v);
      v.forEach((item, i) => walk(item, `${p}[${i}]`));
      if (v.length === 0) out[p] = "[]";
    } else {
      out[p] = JSON.stringify(v);
    }
  };
  walk(obj, prefix);
  return out;
}

export function DiffView({
  baseline,
  candidate,
}: {
  baseline: Record<string, unknown>;
  candidate: Record<string, unknown>;
}) {
  const b = flatten(baseline);
  const c = flatten(candidate);
  const keys = Array.from(new Set([...Object.keys(b), ...Object.keys(c)])).sort();
  const rows = keys.map((k) => ({
    key: k,
    baseline: b[k],
    candidate: c[k],
    same: b[k] === c[k],
    missingB: !(k in b),
    missingC: !(k in c),
  }));
  const diffs = rows.filter((r) => !r.same).length;

  return (
    <div>
      <div className="muted diff-summary">
        {keys.length} fields · <strong className={diffs ? "red" : "green"}>{diffs} differing</strong>
      </div>
      <table className="diff-table">
        <thead>
          <tr>
            <th>field</th>
            <th>baseline</th>
            <th>candidate</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className={r.same ? "" : "diff-row"}>
              <td className="diff-key">{r.key}</td>
              <td className={r.missingB ? "muted" : r.same ? "" : "diff-cell"}>
                {r.missingB ? "—" : r.baseline}
              </td>
              <td className={r.missingC ? "muted" : r.same ? "" : "diff-cell"}>
                {r.missingC ? "—" : r.candidate}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}