# Acknowledgments

## Research references and conceptual inspiration

ContinuityLab's ideas sit on published software-engineering research. These are
**references and inspiration, not reused implementations**: no paper's code was
copied into this repository (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) §4).

- **Delta debugging and the ddmin algorithm** — Andreas Zeller and Rabee
  Hildebrandt, *"Simplifying and Isolating Failure-Inducing Input"*, IEEE
  Transactions on Software Engineering 28(2):183–200, 2002.
  doi:[10.1109/32.988498](https://doi.org/10.1109/32.988498). The ddmin
  minimisation strategy (binary-splitting reduction toward a local minimum)
  informed `src/continuitylab/minimisation/minimiser.py`, which is an
  independent reimplementation adapted to behavioural-contract predicates and
  labelled "locally minimised (ddmin); not proven globally shortest". The
  minimising variant (ddmin) is attributed to Zeller (1999) and Cleve & Zeller
  (2000); the 2002 paper is the canonical citation.
- **Property-based and model-based testing traditions** (QuickCheck lineage,
  state-machine exploration) informed the scenario explorer's deterministic,
  seeded traversal and completeness reporting. Conceptual influence only.
- **Save-versioning and migration practice** in game development (versioned save
  schemas, forward migration, save museums) informed the compatibility-laboratory
  design. The survey of prior art and positioning is recorded in
  [docs/PRIOR_ART.md](docs/PRIOR_ART.md); no global-novelty claim is made.

## Engines, runtimes and tooling

- **Godot Engine** (MIT License) — runtime for the bundled demonstration game
  *Echoes of Outpost 7* and host of the reference `cl_protocol:1` adapter.
  Godot is an external requirement, not redistributed with this project.
  https://godotengine.org
- **Python 3.11+** (PSF License) — runtime.
- **Node.js** (MIT License) — dashboard build toolchain.
- **uv** (Apache-2.0 OR MIT) and **hatchling** (MIT) — environment, build and
  packaging tooling.
- **Playwright** (Apache-2.0) — optional browser acceptance tests.
- The full dependency and toolchain license inventory is in
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## AI-assisted development

ContinuityLab was developed with the assistance of local AI agents running on
the project owner's own machine (DeepSeek Harness), under the direction, review
and verification of the project owner. The AI agents acted as development
tooling: they wrote and reviewed code, ran tests and produced evidence, but all
work was directed, integrated and accepted by the owner, who is the copyright
holder of the original work. No part of this project depends on a remote or
paid AI service at runtime; the software runs entirely locally. This statement
is provided transparently so that authorship and copyright attribution are not
overstated in either direction.

## Community and contributors

Thanks to every open-source project whose public documentation, test suites and
designs informed this work, and to future contributors: see
[CONTRIBUTING.md](CONTRIBUTING.md) for how to participate. Contributions are
accepted under the project's MIT License (inbound = outbound).