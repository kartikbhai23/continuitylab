# ADR-0002: Adapter transport — stdio newline-delimited JSON

- **Status:** Accepted
- **Date:** 2026-12-10

## Context

The adapter protocol must connect the engine to game processes written in arbitrary
languages/engines. Requirements: strict validation, versioning, easy debugging,
bounded supervision, no extra ports or services, cross-platform.

Options considered:
1. **stdio newline-delimited JSON (JSON Lines)** — simple pipes, trivial to supervise,
   easy to log and replay, no network surface.
2. HTTP/REST per adapter — more moving parts, port management, harder cancellation.
3. ZeroMQ/gRPC — heavier dependencies, overkill for a single local child process.
4. Unix domain sockets / named pipes — platform-specific friction on Windows.

## Decision

Adapters are **subprocesses communicating over stdio using newline-delimited JSON**
(one UTF-8 JSON object per line), with a versioned envelope (`cl_protocol: 1`).
The engine supervises the process: bounded startup, per-request timeouts, kill +
cleanup on failure, and a `terminate` handshake for clean shutdown.

## Consequences

- Positive: minimal dependencies; every language with stdio access can implement an
  adapter; messages are trivially logged for reproducibility bundles; cancellation is
  a process signal away.
- Negative: no multiplexing (fine — one adapter per session); large observations must
  stay within reasonable line sizes (documented limit, e.g. 16 MiB per message).
- The protocol is documented in `docs/ADAPTER_PROTOCOL.md` and versioned; breaking
  changes require a protocol version bump.