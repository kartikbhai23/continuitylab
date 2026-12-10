# Waiver Approval Workflow Example

This example demonstrates the full **ContinuityLab** waiver approval loop
without requiring an external game binary:

1. **Detect regression**: evaluate `contract_unwaived.json` against baseline
   (`game-1.0`) and candidate (`game-1.1`) states — the gate fails with
   `overall="violations"`.
2. **Record waiver with reason**: add an approved waiver entry in
   `contract_waived.json` with `waiver_id`, `rule_id`, `justification`,
   `approved_by`, `date`, and `scope.version_pairs`.
3. **Gate passes with waiver**: re-evaluate with `contract_waived.json` — the
   gate passes with `overall="waived_only"`.
4. **Report shows waived status**: each verdict reports `status="waived"` and
   the matching `waiver_id`.

## Running the walkthrough

```sh
uv run python examples/waiver-workflow/walkthrough.py
```

## Validating the contract files

```sh
uv run continuitylab validate contract examples/waiver-workflow/contract_unwaived.json
uv run continuitylab validate contract examples/waiver-workflow/contract_waived.json
```
