# Handoff — public alpha publication (agent: lead)

## Current objective

Publish ContinuityLab as a completely free, publicly accessible open-source
project under the MIT License, with verified third-party attribution and no
private information exposed. Owner approval for publication was given explicitly
in the 2026-12-10 request.

## Completed work

1. **Identity:** GitHub handle `kaykriz` (verified via `gh api user`). Repository-local
   git attribution set to `kaykriz <94218427+kaykriz@users.noreply.github.com>`
   (privacy-preserving noreply email). No real name, private email or invented
   organisation used anywhere.
2. **History hygiene:** all 13 pre-publication commits rewritten with
   `git-filter-repo` (mailmap for identity, literal replacement of the private
   home path). Verified: 0 private-path occurrences in `git log -p origin/main`;
   remote commit authors are the noreply identity. Backup of the pre-rewrite
   history kept locally at `.audit-scratch/pre-rewrite-backup` (not published).
3. **Licensing:** LICENSE is the unmodified standard MIT text with copyright
   line `Copyright (c) 2026 kaykriz`. pyproject uses SPDX `license = "MIT"`
   (wheel metadata: `License-Expression: MIT` + `License-File: LICENSE`).
4. **Third-party review:** `THIRD_PARTY_NOTICES.md` generated from local evidence
   (dist-info METADATA/licenses, package-lock.json): runtime deps, dev extras,
   npm toolchain grouped by license (incl. CC-BY-4.0 caniuse-lite attribution and
   MPL-2.0 certifi notice), reused-code position (none), assets/fonts/audio
   (none bundled), bundled artifacts, external tools. `ACKNOWLEDGMENTS.md`
   separates research references (ddmin: Zeller & Hildebrandt 2002,
   doi:10.1109/32.988498) from reused implementations (none) and states the
   AI-assisted-development position transparently.
5. **Public accessibility docs:** README gained "Building from source",
   "Contributing" and "Development assistance" sections; CONTRIBUTING gained the
   dashboard build step and the notices pointers; issue tracker is open on the
   public repo.
6. **Publication:** public repository `https://github.com/kaykriz/continuitylab`
   created and pushed (branch `main`); tag `v0.1.0-alpha` pushed; GitHub release
   `v0.1.0-alpha` created with the wheel (141,438 bytes) and sdist (299,466 bytes)
   attached. No PyPI publication (owner chose GitHub release only).
7. **Pre-publication verification:** full suite 139 passed (Godot e2e enabled);
   rebuilt artifacts leak-free; anonymous clone and anonymous asset download
   (HTTP 200) verified; repository visibility public with issues enabled.

## Modified files

- `LICENSE`, `README.md`, `CONTRIBUTING.md`, `pyproject.toml`
- `THIRD_PARTY_NOTICES.md` (new), `ACKNOWLEDGMENTS.md` (new)
- `DEVELOPMENT_STATUS.md` (header), all history (identity + path rewrite)
- Git remote `origin` added; tag `v0.1.0-alpha`; release created

## Technical decisions

- Copyright holder is the owner's GitHub handle (no real name, no organisation).
- Dependencies are installed from public indexes, not vendored; notices document
  them rather than bundling license texts.
- npm toolchain is build-time only; the compiled `dashboard/dist` is a
  ContinuityLab-owned MIT build artifact bundled into releases.
- History rewritten rather than squashed: preserves the verified milestone
  history while removing private paths and placeholder identities.

## Test results (commands)

- `CONTINUITYLAB_GODOT_BIN=<godot> LIBGL_ALWAYS_SOFTWARE=1 .venv/bin/python -m pytest -q` → 139 passed.
- Leak scans: `git log -p origin/main` and all build artifacts scanned for
  developer home paths and private email addresses → 0 hits.
- `git clone --depth 1 https://github.com/kaykriz/continuitylab.git` (anonymous) → success, LICENSE copyright correct.
- `curl -sIL <release asset URL>` → final HTTP 200 (anonymous download).
- `gh api repos/kaykriz/continuitylab` → visibility=public, issues=true.

## Unresolved issues

- None blocking. Optional follow-ups: PyPI publication (needs owner token),
  GitHub community health files beyond CONTRIBUTING (code of conduct, issue
  templates) if desired.

## Exact next steps

1. Monitor the public issue tracker for alpha feedback.
2. If a PyPI release is ever wanted, obtain owner authorization and a PyPI token.
3. Keep THIRD_PARTY_NOTICES.md / ACKNOWLEDGMENTS.md current with dependency changes.

## Verified vs unfinished

- **Verified:** everything under Test results above; publication state queried
  via the GitHub API and anonymous HTTP.
- **Unfinished:** none for the alpha publication scope.

## Addendum — organic discovery preparation (same day)

- Topics (15) and a concise alpha-labelled description set via the GitHub API.
- `media/` added: `demo.gif` (12-frame dashboard journey, 249 KB), four genuine
  dashboard screenshots captured with Playwright from `continuitylab demo`, and
  `social-preview.png` (1280×640). README gained a "See it in action" section.
- CI/Release Gate failure root-caused and fixed: hatchling force-includes
  `dashboard/dist`, which was gitignored, so every fresh-clone install failed.
  The compiled dashboard (204 KB, byte-identical rebuild verified) is now a
  committed build artifact with a CI freshness guard (`git diff --exit-code`).
  CI and Release Gate verified green on the fix commit.
- Five starter issues (#1–#5) created with verified premises (rule-kind examples,
  waiver surfacing, gate waiver tests, waiver-workflow example, alpha feedback).
- `docs/COMMUNITY_LAUNCH.md` written: outreach plan, communities, posting
  guidelines, approval gate, metrics. **No external posts published** (owner
  approval required for each).
- Social preview has no public REST endpoint (404); artwork ships in-repo with
  one-click upload instructions for the owner.
