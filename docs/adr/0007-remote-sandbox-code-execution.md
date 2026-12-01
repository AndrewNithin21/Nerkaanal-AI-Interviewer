# ADR-0007: Remote sandboxed code execution (Judge0)

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
The coding round runs untrusted code in Python, SQL, JavaScript, Java and Go. Running it on our API host would be a severe security risk, and free hosts can't run nested sandboxes.

## Decision
- Execute code through **Judge0 CE**: the RapidAPI-hosted instance in production, and a self-hosted Docker instance optionally in local dev.
- Access goes through a `ports.CodeRunner` interface.
- The API proxies the requests, enforcing rate limits and attaching hidden tests server-side. Candidates never see the hidden tests.

## Alternatives considered
- **Piston:** good, but the public instance now restricts usage, so it would need self-hosting.
- **In-process / Docker-in-API execution:** unacceptable risk on shared free hosts.
- **Browser-side execution (Pyodide/WASM):** good for Python "Run", but hidden tests must not ship to the client. It is a possible future enhancement for instant sample runs.

## Consequences
- Strong isolation and broad language support.
- Free-tier quota limits. Mitigated by per-interview run caps and graceful degradation (EF-07).
