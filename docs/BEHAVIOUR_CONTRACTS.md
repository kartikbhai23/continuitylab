# Behavioural Compatibility Contracts — authoring guide

**Status:** normative for contract authors. Schema: `cl-contract/1`.
Evaluator: `src/continuitylab/contracts/` (closed set of rule kinds, ADR-0003).

Contracts are how ContinuityLab distinguishes **intended behaviour changes**
from **unintended regressions**. They are declarative JSON — they never contain
executable code, and the evaluator is a closed first-party implementation.

---

## 1. Model

A contract file declares:

- a set of **rules**, each asserting one compatibility property over a pair of
  canonicalised observation documents (baseline vs candidate);
- optional **waivers**, each explicitly approving one rule's violation as an
  intended change, with justification, approver, date, optional expiry and
  optional scope.

Evaluation happens at two points in a run:

1. **Per step** — after every action, to attribute the *first meaningful
   divergence* to a rule (steps with execution errors are skipped).
2. **At the end** — against the final observations of both versions.

Per-rule statuses: `pass`, `violated`, `waived`, `not_applicable` (vacuous).
Per-contract overall: `pass`, `pass_with_warnings`, `waived_only`, `violations`.
Run verdicts combine contract results with execution outcomes (see
`docs/ADAPTER_PROTOCOL.md` §3.7 and the CLI exit codes).

## 2. File schema

```json
{
  "schema": "cl-contract/1",
  "contract_id": "quest-continuity",
  "title": "Quest progression must survive the 1.1 update",
  "description": "Optional long-form description.",
  "rules": [ ... ],
  "waivers": [ ... ]
}
```

- `schema`: must be `cl-contract/1`.
- `contract_id`: unique, `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`.
- `rules`: 1..N rules; `rule_id` unique within the file.
- `waivers`: 0..N; each must reference an existing `rule_id`.

Unknown fields are rejected (strict).

### 2.1 Common rule fields

| Field | Type | Notes |
|---|---|---|
| `rule_id` | string | Unique within the contract. |
| `kind` | string | One of the four rule kinds below. |
| `severity` | `regression \| warning \| info` | Default `regression`. Only `regression` violations fail the gate. |
| `description` | string | Human-readable. |
| `rationale` | string | Why this property matters (shown in reports). |

### 2.2 Paths

Paths are dotted (`quests.q_reactor.status`). Wildcard `*` matches one list
element or dict key; its use is rule-kind specific (below). Paths resolve
against **canonicalised** observations: dict keys sorted, finite floats rounded
to 9 decimals, declared set paths sorted (see the game profile's `set_paths`).

## 3. Rule kinds

### 3.1 `pattern_preservation` — structural invariants

> "Whatever shape the baseline exhibits, the candidate must exhibit the same
> shape with the same bindings."

```json
{
  "kind": "pattern_preservation",
  "rule_id": "completed-stays-completed",
  "when": {"quests": {"$qid": {"status": "completed"}}},
  "then": {"quests": {"$qid": {"status": "completed"}}}
}
```

- `when` is matched against the **baseline**; every match produces a *binding*
  (e.g. `{"qid": "q_reactor"}`).
- `then` is matched against the **candidate** with those bindings fixed.
- If `when` matches nothing → `not_applicable` (vacuously satisfied).
- If any binding fails `then` → `violated`, with the failing binding recorded.

Pattern syntax:

- `"$name"` as a dict **key** captures that key's value into binding `name`.
- `"$name"` as a dict **value** asserts the value equals a previously captured
  binding (conjunction semantics: all parts of one pattern object must match
  together; bindings accumulate across sibling keys and list elements).
- `"$any"` matches any single value (key or value position).
- Literal keys/values match exactly.
- Lists: a pattern list matches element-wise; a single-element pattern list
  applies to every element (conjunction across elements).
- Key-capture keys must not be mixed with literal/`$any` keys in the same
  object (validated at load time).

Typical uses: "completed quests stay completed", "unlocked abilities keep
their flags", "region accessibility implies discoverability".

### 3.2 `value_compare` — point comparisons

Two forms (mutually exclusive, validated):

**Cross form** — compare baseline vs candidate at concrete paths:

```json
{"kind": "value_compare", "rule_id": "energy-cap-stable",
 "op": "eq", "baseline_path": "energy.max", "candidate_path": "energy.max"}
```

**Literal form** — compare one side against a literal:

```json
{"kind": "value_compare", "rule_id": "no-negative-energy",
 "op": "gte", "side": "candidate", "path": "energy.current", "value": 0}
```

Ops: `eq`, `ne`, `lt`, `lte`, `gt`, `gte` (numeric, both sides), `exists`,
`missing` (literal form only). Paths must be concrete (no `*`) — use
`numeric_delta` for per-item wildcard checks.

### 3.3 `set_compare` — unordered list properties

```json
{"kind": "set_compare", "rule_id": "abilities-never-lost",
 "set_op": "superset",
 "baseline_path": "abilities.unlocked",
 "candidate_path": "abilities.unlocked"}
```

`set_op`: `superset` (candidate ⊇ baseline), `subset` (candidate ⊆ baseline),
`equal`, `disjoint`. Both paths concrete; values must be lists. Elements are
compared as canonicalised JSON (order-insensitive).

Typical uses: "unlocked abilities are never lost", "known recipes never
disappear", "reachable regions never become unreachable".

### 3.4 `numeric_delta` — bounded numeric drift

```json
{"kind": "numeric_delta", "rule_id": "item-counts-stable",
 "baseline_path": "inventory.items.*.count",
 "candidate_path": "inventory.items.*.count",
 "tolerance": 0,
 "exclude_skeletons": ["inventory.items.quest_item.count"]}
```

- Concrete paths: `|candidate − baseline| ≤ tolerance` (default 0).
- Wildcard paths: matches are **paired by concrete path** (same skeleton), so
  `inventory.items.*.count` checks every item quantity individually. A
  baseline match with no candidate counterpart → violated (item lost).
- `exclude_skeletons`: path patterns (concrete or wildcard) excluded from the
  check — e.g. quantities the update intentionally rebalances.
- Non-numeric values at matched paths → violated.

## 4. Waivers — intended changes, explicitly approved

```json
{
  "waivers": [{
    "waiver_id": "w-scan-delayed",
    "rule_id": "abilities-never-lost",
    "justification": "v1.1 intentionally moves the scan ability to the v1.2 reward track; players keep it via the backup terminal.",
    "approved_by": "lead@outpost.dev",
    "date": "2026-12-01",
    "expires": "2027-06-01",
    "scope": {
      "version_pairs": [["game-1.0", "game-1.1"]],
      "fixture_tags": ["quest"]
    }
  }]
}
```

- A waiver applies only to violations of its `rule_id`.
- `justification` (≥ 10 chars), `approved_by` and `date` are mandatory —
  waivers are audit artefacts, shown in every report.
- `expires`: ISO date; expired waivers are ignored (the violation resurfaces).
- `scope.version_pairs`: restrict to specific (baseline, candidate) pairs.
- `scope.fixture_tags`: fixture must carry at least one listed tag.
- Waived violations produce status `waived` and contract overall `waived_only`;
  the run verdict becomes `waived` (exit code 0) — the change is *known and
  approved*, not silently ignored.

## 5. Evaluation context

Rules are evaluated with:

- `baseline_version_id` / `candidate_version_id` (waiver scope matching),
- fixture tags (waiver scope matching),
- run date (waiver expiry).

## 6. Authoring guidance

1. **Declare invariants, not implementation.** "Abilities are never lost"
   survives refactors; "ability X is at list index 2" does not.
2. **Prefer `set_compare` over order-sensitive checks** for collections;
   declare set paths in the game profile so canonicalisation sorts them.
3. **Use `severity: warning`** for properties you want reported but not
   gate-failing (e.g. cosmetic ordering).
4. **One property per rule.** Reports attribute violations per rule; compound
   rules hide which property broke.
5. **Waive deliberately.** A waiver is a public statement that a behaviour
   change is intended. Never waive to make CI green without recording why.
6. **Test contracts against the mock game** (`continuitylab validate contract`
   plus a mock run) before trusting them on real versions.
7. **Keep observations small.** Contracts reason over observation documents;
   volatile or huge observations cause noise and hit the 16 MiB protocol cap.

## 7. Worked examples for all four rule kinds

Each example below is a minimal, valid `cl-contract/1` contract paired with
baseline and candidate observation documents and the expected evaluation
verdict.

### 7.1 `pattern_preservation`

**Contract:**

```json
{
  "schema": "cl-contract/1",
  "contract_id": "example-pattern-preservation",
  "title": "Completed quests stay completed",
  "rules": [
    {
      "kind": "pattern_preservation",
      "rule_id": "completed-stays-completed",
      "when": {"quests": {"$qid": {"status": "completed"}}},
      "then": {"quests": {"$qid": {"status": "completed"}}}
    }
  ],
  "waivers": []
}
```

**Baseline observation:**

```json
{
  "quests": {
    "q_reactor": {"status": "completed"},
    "q_beacon": {"status": "active"}
  }
}
```

**Candidate observation (passing):**

```json
{
  "quests": {
    "q_reactor": {"status": "completed"},
    "q_beacon": {"status": "completed"}
  }
}
```

- **Expected verdict:** rule `completed-stays-completed` → `pass`; contract overall → `pass`.

**Candidate observation (violated):**

```json
{
  "quests": {
    "q_reactor": {"status": "active"},
    "q_beacon": {"status": "active"}
  }
}
```

- **Expected verdict:** rule `completed-stays-completed` → `violated` (binding `{"qid": "q_reactor"}` fails `then`); contract overall → `violations`.

### 7.2 `value_compare`

**Contract (cross form + literal form):**

```json
{
  "schema": "cl-contract/1",
  "contract_id": "example-value-compare",
  "title": "Energy cap is unchanged and current energy is non-negative",
  "rules": [
    {
      "kind": "value_compare",
      "rule_id": "energy-cap-stable",
      "op": "eq",
      "baseline_path": "energy.max",
      "candidate_path": "energy.max"
    },
    {
      "kind": "value_compare",
      "rule_id": "no-negative-energy",
      "op": "gte",
      "side": "candidate",
      "path": "energy.current",
      "value": 0
    }
  ],
  "waivers": []
}
```

**Baseline observation:**

```json
{"energy": {"current": 40, "max": 100}}
```

**Candidate observation (passing):**

```json
{"energy": {"current": 25, "max": 100}}
```

- **Expected verdict:** both rules → `pass`; contract overall → `pass`.

**Candidate observation (violated):**

```json
{"energy": {"current": -5, "max": 80}}
```

- **Expected verdict:** `energy-cap-stable` → `violated` (`80 != 100`), `no-negative-energy` → `violated` (`-5 < 0`); contract overall → `violations`.

### 7.3 `set_compare`

**Contract:**

```json
{
  "schema": "cl-contract/1",
  "contract_id": "example-set-compare",
  "title": "Unlocked abilities are never lost",
  "rules": [
    {
      "kind": "set_compare",
      "rule_id": "abilities-never-lost",
      "set_op": "superset",
      "baseline_path": "abilities.unlocked",
      "candidate_path": "abilities.unlocked"
    }
  ],
  "waivers": []
}
```

**Baseline observation:**

```json
{"abilities": {"unlocked": ["dash", "scan"]}}
```

**Candidate observation (passing):**

```json
{"abilities": {"unlocked": ["scan", "dash", "grapple"]}}
```

- **Expected verdict:** rule `abilities-never-lost` → `pass` (order-insensitive superset); contract overall → `pass`.

**Candidate observation (violated):**

```json
{"abilities": {"unlocked": ["dash", "grapple"]}}
```

- **Expected verdict:** rule `abilities-never-lost` → `violated` (`"scan"` missing from candidate); contract overall → `violations`.

### 7.4 `numeric_delta`

**Contract:**

```json
{
  "schema": "cl-contract/1",
  "contract_id": "example-numeric-delta",
  "title": "Item counts stay within tolerance",
  "rules": [
    {
      "kind": "numeric_delta",
      "rule_id": "item-counts-stable",
      "baseline_path": "inventory.items.*.count",
      "candidate_path": "inventory.items.*.count",
      "tolerance": 1
    }
  ],
  "waivers": []
}
```

**Baseline observation:**

```json
{
  "inventory": {
    "items": {
      "medkit": {"count": 3},
      "cell": {"count": 10}
    }
  }
}
```

**Candidate observation (passing):**

```json
{
  "inventory": {
    "items": {
      "medkit": {"count": 2},
      "cell": {"count": 11}
    }
  }
}
```

- **Expected verdict:** rule `item-counts-stable` → `pass` (`|2 - 3| <= 1` and `|11 - 10| <= 1`); contract overall → `pass`.

**Candidate observation (violated):**

```json
{
  "inventory": {
    "items": {
      "medkit": {"count": 0},
      "cell": {"count": 10}
    }
  }
}
```

- **Expected verdict:** rule `item-counts-stable` → `violated` (`|0 - 3| = 3 > 1` at `inventory.items.medkit.count`); contract overall → `violations`.

## 8. Combined example (Echoes of Outpost 7)

```json
{
  "schema": "cl-contract/1",
  "contract_id": "outpost-continuity",
  "title": "Outpost 7 progression continuity",
  "rules": [
    {"kind": "pattern_preservation", "rule_id": "completed-stays-completed",
     "severity": "regression",
     "when": {"quests": {"$qid": {"status": "completed"}}},
     "then": {"quests": {"$qid": {"status": "completed"}}}},
    {"kind": "set_compare", "rule_id": "abilities-never-lost",
     "set_op": "superset",
     "baseline_path": "abilities.unlocked", "candidate_path": "abilities.unlocked"},
    {"kind": "set_compare", "rule_id": "regions-never-lost",
     "set_op": "superset",
     "baseline_path": "world.accessible_regions", "candidate_path": "world.accessible_regions"},
    {"kind": "numeric_delta", "rule_id": "item-counts-stable",
     "baseline_path": "inventory.items.*.count",
     "candidate_path": "inventory.items.*.count", "tolerance": 0},
    {"kind": "value_compare", "rule_id": "energy-cap-stable",
     "op": "eq", "baseline_path": "energy.max", "candidate_path": "energy.max"}
  ],
  "waivers": []
}
```