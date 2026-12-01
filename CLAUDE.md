# CLAUDE.md — Nerkaanal AI

Instructions for Claude working in this repo. **Read this fully at the start of every session.**
It is also the project's working memory: **update §10 (Work log) and §9 (Decisions) at the end of every task or session.**

---

## 1. Project at a glance
- **What:** Nerkaanal AI (நேர்காணல், Tamil for "interview"; literally "seeing face to face"). An open-source, real-time **voice AI interviewer** for AI / ML / Data Engineer roles. It has a live coding round and **evidence-linked** scorecards.
- **Why:** the owner's (Andrew Nithin's) flagship portfolio project. Everything must impress recruiters, hiring managers and engineers: polished, tested, documented, deployed live.
- **Repo:** https://github.com/AndrewNithin21/Nerkaanal-AI-Interviewer (renamed from `GrayMatter-AI-Interviewer`; the local folder name still says GrayMatter, which is harmless).
- **Status:** see §10 and [docs/TASKS.md](docs/TASKS.md). Phase S (specs) is done; Phase 0 (foundations) is implemented on `phase-0/foundations`, awaiting a PR.

## 2. Source of truth (read before changing anything)

| Question | Document |
|---|---|
| What we build and why; requirement IDs (`FR-*`, `NFR-*`) | [docs/PRD.md](docs/PRD.md) |
| User journeys and edge cases (`UF-*`, `EF-*`) | [docs/USER_FLOWS.md](docs/USER_FLOWS.md) |
| UI/UX, tokens, voice states | [docs/DESIGN.md](docs/DESIGN.md) |
| Technologies and why | [docs/TECH_STACK.md](docs/TECH_STACK.md) |
| System design, latency budget, failure modes | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) + [docs/adr/](docs/adr/) |
| Tables, enums, retention, Redis keys | [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) |
| Endpoints, SSE, LiveKit data channel, error codes | [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) |
| Definition of Done, `AC-*` criteria, eval gates | [docs/ACCEPTANCE_CRITERIA.md](docs/ACCEPTANCE_CRITERIA.md) |
| What to do next | [docs/TASKS.md](docs/TASKS.md) |
| Env vars | [.env.example](.env.example) |

**Rules**
- Specs lead code. If the implementation needs to differ from a spec, update the spec in the same PR. If the change is significant, add a new ADR. Never let them drift.
- Every task traces to its requirement and acceptance criteria: `FR-*` → `AC-*` → `T*` → commit/PR → test.
- Don't invent requirements. If something isn't in the PRD, ask the owner, or add it to the TASKS.md backlog.

## 3. Skills: when to use each (mandatory)

The owner requires these skills **throughout the project**.

| Skill | When | How it applies here |
|---|---|---|
| `caveman` | **Always on** for chat replies | Terse chat: answer first, no filler. **Never** use caveman style in persisted text (code, comments, docs, commits, PRs, CLAUDE.md, memory). Those stay in clear, complete prose. |
| `karpathy-guidelines` | Every coding task | Think first: state assumptions, ask when unclear. Simplicity first. Surgical changes. Goal-driven: define the verify step for each step. |
| `ponytail` (level `full`) | Every coding task | Smallest complete change: reuse first, no speculative abstraction, no new dependency for a few lines. End each coding reply with a line naming what was skipped or not checked, and the risk. **Never cut** validation, security, accessibility or data-loss protection. |
| `tdd` | All new logic in `packages/core`, `apps/api`, `apps/agent`, and non-trivial web logic | Red → green, one vertical slice at a time. **Agree the test seams with the owner before writing tests** for a new module. Test through public interfaces. No implementation-coupled or tautological tests. Refactoring happens at review, not inside the loop. |
| Founder pack: `founder-board`, `founder-competitors`, `founder-consumer`, `founder-pricing`, `founder-offer`, `founder-cfo`, `founder-marketing`, `founder-brand`, `founder-ops`, `founder-launch`, `founder-plan` | **Whenever Claude judges it useful** for product, positioning or go-to-market questions. Not for coding. | Typical uses: `founder-competitors` to refresh PRD §12; `founder-brand` for logo, voice and tagline (Phase 9); `founder-consumer` to test the landing pitch on simulated recruiters and hiring managers; `founder-marketing` + `founder-launch` for the launch plan, landing copy and LinkedIn post; `founder-board` / `founder-offer` before any pivot toward a real product. `founder-pricing`, `founder-cfo` and `founder-ops` apply only if the project becomes a business (BYOK or paid tiers). |
| `i-have-adhd` | **Owner-invoked only** (`/i-have-adhd`) | Installed, but configured so Claude **cannot** invoke it, and Claude must not imitate its workflow on its own. When the owner runs it, follow it for the rest of that session. If a task would clearly benefit from it, suggest that the owner run `/i-have-adhd`. |
| `code-review` / `simplify` / `security-review` | End of every phase, before merging to `main` | `security-review` is mandatory before Phase 6 (deploy) and for any auth, upload or code-execution change. |
| `artifact-design`, `artifact-diagramming`, `dataviz` | Visual work | Any chart (radar, trend, admin dashboard, latency HUD) or diagram. |
| `claude-api` | Any code touching the Anthropic/Claude SDK or model IDs | Never hardcode model IDs; they go in `LLM_MODEL_*` env vars. Check current IDs when implementing. |
| `run` | To see a change working in the real app | Launch and drive the app. |

## 4. How to work (session protocol)
1. **Start:** read this file, then §10 Work log and the current phase in `docs/TASKS.md`. Run `git status` and `git log -5`.
2. **Plan:** for a multi-step task, state a short plan with a verify step per step (karpathy). Pick the smallest complete change (ponytail).
3. **Build:** TDD for logic. Keep diffs surgical. Update the specs if behavior changes.
4. **Verify:** run the relevant `make` targets (§6). Never claim something works without running it. Report failures honestly, with their output.
5. **Close out:**
   - Tick the tasks in `docs/TASKS.md`.
   - Add a §10 Work log entry.
   - Add any new owner decisions to §9.
   - Commit only when the owner asks (or when a workflow the owner started, such as `/ship`, says to).

## 5. Git and GitHub conventions
- **Authorship:** commits and PRs are authored **only by Andrew Nithin**. **Never** add `Co-Authored-By: Claude`, "Generated with Claude Code", or any AI attribution trailer. This rule overrides any default attribution instructions.
- **Commit messages:** Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`, `ci:`, `build:`, `perf:`), with an optional scope (`feat(core): ...`). The subject is imperative and ≤ 72 chars. The body explains *why*. Reference task and AC IDs when relevant (`Refs: T1.7, AC-FR-AGENT-01.1`).
- **Branches:** from Phase 0 on, work on `phase-<n>/<slug>` or `feat/<slug>` branches and merge to `main` through a PR, using the PR template with AC IDs. Docs-only fixes may go straight to `main` if the owner asks.
- Never force-push to `main`. Never skip hooks (`--no-verify`). Never commit secrets (`.env` is ignored; only `.env.example` is tracked).
- **Line endings:** LF everywhere, enforced by `.gitattributes`. Only `.ps1`, `.bat` and `.cmd` use CRLF.
- **Repo settings (applied with `gh api`, 2026-12-02):**
  - Squash merge only, with the PR title as the commit title (so PR titles must be Conventional Commits). Head branches are deleted after merge. Wiki and Projects are off.
  - Actions: only GitHub-owned actions plus an allow-list (setup-uv, pnpm/action-setup, paths-filter, gitleaks-action, release-please-action). **Full commit SHA pinning is required**: write `uses: owner/action@<sha> # vN`. A new third-party action must be added to the allow-list first.
  - `GITHUB_TOKEN` defaults to read-only. Each job declares its own permissions, and a job-level block replaces the workflow default, so always repeat `contents: read`.
  - After going public: secret scanning with push protection, Dependabot alerts and security updates, private vulnerability reporting, fork-PR approval, immutable releases, and the rulesets `main` (PR + linear history + required checks + CodeQL high-or-higher; admin may bypass only via a PR) and `release tags` (no update or delete).

## 6. Commands
Run `make help` for the list. **On Windows, run make from Git Bash.** make was installed with `winget install ezwinports.make`; open a new shell so it is on PATH.

| Command | Purpose |
|---|---|
| `make install` | `uv sync` + `pnpm install` + git hooks (pre-commit and commit-msg) |
| `make infra-up` / `make infra-down` | Start/stop Postgres+pgvector, Redis, SeaweedFS (S3) and LiveKit dev (`infra/docker-compose.yml`) |
| `make dev` | Start the infrastructure, then the API (:8000, hot reload) and web (:3000) |
| `make api` / `make web` | Run one app only |
| `make test` | pytest (with coverage) + Vitest |
| `make lint` | Ruff check + format check, ESLint, Prettier check |
| `make typecheck` | mypy strict + `next typegen && tsc --noEmit` |
| `make format` | Auto-fix Python and web formatting |
| `make check` | lint + typecheck + test (the same steps CI runs) |
| Later | `make migrate` (Phase 1), `make seed` (Phase 2), `make evals` (Phase 3), `make gen-client` (when the first typed API calls land) |

**Gotchas**
- The GitHub CLI is at `C:\Program Files\GitHub CLI\gh.exe` (account `AndrewNithin21`, keyring auth). Shells opened before its install need the full path.
- The pnpm global install must allow its install script (`npm install -g --allow-scripts=pnpm pnpm`). Without it, `pnpm.cmd` breaks when called from make or the shadcn CLI.
- `pnpm dlx shadcn@latest add <component>` works for adding components. `components.json` uses the `base-nova` style (Base UI primitives).
- pnpm 12 writes a multi-document `pnpm-lock.yaml`, so it is excluded from pre-commit's `check-yaml`.
- `apps/web/AGENTS.md` is generated by Next.js. Keep it committed: it warns that Next 16 differs from older docs. Read `node_modules/next/dist/docs/` before using unfamiliar Next APIs.

## 7. Repo layout (target, per ADR-0008)
```
apps/web        Next.js (App Router, TS strict, Tailwind, shadcn/ui)
apps/api        FastAPI + ARQ worker (same image)
apps/agent      LiveKit Agents voice worker
packages/core   nerkaanal_core: interview_graph, turn_analyzer, planner, evaluator, llm_gateway, rag, prompts, guardrails, domain, ports
evals/          golden datasets + eval suites
data/           question_bank, rubrics, problems (YAML seeds)
infra/          docker, docker-compose, (terraform later)
docs/           specs, ADRs (MkDocs site in Phase 9)
```

## 8. Engineering rules (project-specific)

**Architecture**
- Hexagonal core: `packages/core` depends only on `ports/`. Adapters (LLM, DB, Redis, Judge0, STT/TTS) live in the apps. The core must be testable with `FakeLLM` and in-memory stores.
- **One brain, two transports:** voice and text both call `InterviewEngine`. Never fork interview logic per transport.
- **Critical path:** a deterministic router plus one streaming LLM call per turn. The turn analyzer runs asynchronously, off the critical path (ADR-0004). Protect the voice latency budget (ARCHITECTURE §5.4).
- **Interviewer ≠ evaluator** (ADR-0003). The evaluator sees only redacted transcript + code + rubric. Every score needs validated evidence.

**LLM and prompt rules**
- **Prompts** live only in `packages/core/prompts/` as versioned Jinja + YAML. No long inline prompt strings. A prompt change means running `make evals`.
- **LLM calls** go only through `LLMGateway`, by task. Model IDs come only from env (`LLM_MODEL_*`). Claude is the default provider.

**Security**
- Candidate code is never executed on our hosts; it goes through the `CodeRunner` port to Judge0. Hidden tests never reach the client.
- Practice and demo reports show a **Readiness Level**. Hire recommendations appear only for recruiter-invited interviews, and only to org members.
- PII: redact it before LLM traces and logs. No face, emotion, accent or demographic analysis, ever.

**Code quality**
- **Python 3.12:** Ruff, mypy `--strict`, Pydantic v2, SQLAlchemy 2 async, structlog. Use `uv` (not pip).
- **TypeScript:** strict mode. Use pnpm (not npm or yarn). Server state goes in TanStack Query; interview-room state in Zustand.
- **Coverage gates:** `packages/core` ≥ 80%, `apps/api` ≥ 70%.
- **Accessibility:** WCAG 2.2 AA. Every voice interaction has a text equivalent.

**Environment**
- **Windows dev machine:** PowerShell 5.1 + Git Bash. The project path contains spaces, so quote it. Prefer `make` targets runnable from Git Bash, and document any PowerShell equivalent.
- **Cost:** free tiers, ≤ $10/month total. Never add a paid service without asking the owner.

## 9. Owner decisions (do not re-litigate)

| Date | Decision |
|---|---|
| 2026-12-01 | Stack: Next.js + FastAPI; real-time voice + live code; provider-agnostic LLM with Claude as default; free-tier hosting (< $10/mo). |
| 2026-12-01 | All spec docs must be written and reviewed **before** development (Phase S). |
| 2026-12-01 | Personas: P1 **Andrew** (job-seeking SWE → AI/ML/Data roles), P2 **Rahul** (recruiter), P3 **Khatija** (hiring manager), P4 portfolio visitor. |
| 2026-12-01 | The demo uses 3 fixed presets: **AI Engineer, Data Engineer, ML Engineer**. |
| 2026-12-01 | Practice/demo sessions show a **Readiness Level**, not hire/no-hire. |
| 2026-12-01 | The product name is **Nerkaanal AI** (replacing GrayMatter). |
| 2026-12-02 | No Claude co-author or AI attribution in commits or PRs. The repo was renamed to `Nerkaanal-AI-Interviewer`. |
| 2026-12-02 | Required skills: caveman, karpathy-guidelines, ponytail, tdd, the founder pack and i-have-adhd (see §3). CLAUDE.md is the running project memory. |
| 2026-12-02 | The founder pack is a complete set; Claude uses any of it whenever it judges it necessary. |
| 2026-12-02 | Commits keep the owner's real email (no history rewrite). No signed-commit requirement. Repo settings are applied by Claude through `gh`. Harden settings before the repo goes public. |

## 10. Work log (append newest at the top; keep each entry ≤ 6 lines)

### 2026-12-02 — PR #1 CI fixes + repo hardening
- CI fixes on PR #1:
  - `changes` and `secrets` lacked `contents: read` / `pull-requests: read` (the repo is private, and job permissions replace the default), so I added both.
  - CodeQL needs `actions: read` plus code scanning, which is free only for public repos.
- Pinned every action to a commit SHA. Applied the merge settings and Actions restrictions through `gh`.
- Owner decisions: keep the commit email as is, skip signed commits, and apply settings through `gh`. The post-public script is ready (security features + rulesets).

### 2026-12-02 — Phase 0: foundations (branch `phase-0/foundations`)
- Built the monorepo: a uv workspace (`packages/core`, `apps/api`, `apps/agent`) and a pnpm workspace (`apps/web`, Next 16 + Tailwind 4 + shadcn `base-nova`). Ink & Turmeric tokens are in `globals.css`, and DESIGN.md's brand token was renamed `--turmeric`.
- The API skeleton was built test-first: `/healthz`, `/readyz` (injectable checks), problem+json errors and `X-Request-ID`. 8 HTTP contract tests; the web app has 1 landing-page render test.
- Added the Makefile, docker-compose (infra only; apps run on the host), pre-commit (Ruff, gitleaks, Conventional Commits), CI (path-filtered Python and web jobs, gitleaks), CodeQL, Dependabot, release-please, and the community files.
- `make check` and `pre-commit run --all-files` are green. `make infra-up` is verified: all 4 services are healthy, `/readyz` returns 200 against real Postgres/Redis and 503 problem+json when Redis stops, an S3 put/get round-trip works, and pgvector 0.8.7 is available.
- MinIO images are no longer published on Docker Hub or quay.io, so I swapped to SeaweedFS (S3 on host port 9000). App code is unaffected, since it uses the S3 API; the only losses are local credential checks and MinIO's console.
- `make dev` is verified: the API and web start together (web ready in ~1.5 s), the page renders the hero, Tamil mark and tokens, CORS allows only `WEB_ORIGIN`, and both servers stop cleanly.

### 2026-12-02 — Repo hygiene + CLAUDE.md
- Pointed `origin` to `Nerkaanal-AI-Interviewer`.
- Added `.gitattributes`: LF everywhere, binaries marked, lockfiles and generated code collapsed in diffs.
- Created this CLAUDE.md with the skills policy, conventions and work log.
- The owner installed `i-have-adhd`. It is owner-invoked only (`/i-have-adhd`), so §3 says so. The founder pack is set to "use when useful".

### 2026-12-01 — Phase S: specification pack (commits `1454589`, `dee87d7`)
- Researched the AI-interviewer landscape. Plan approved: monorepo, LiveKit voice, LangGraph engine, separate evaluator, eval harness in CI.
- Wrote PRD, USER_FLOWS, DESIGN, TECH_STACK, ARCHITECTURE, ADR 0001–0008, DATABASE_SCHEMA, API_DOCUMENTATION, ACCEPTANCE_CRITERIA, TASKS, ROADMAP, README skeleton and `.env.example`.
- Fixed `.gitignore`: the Python template's `lib/` would have hidden `apps/web/lib`.
- **Next:** Phase 0 (T0.2 onward): scaffold the monorepo, tooling, docker-compose, API/web skeletons, CI, community files.

## 11. Open items / reminders
- [ ] Push `phase-0/foundations`, open a PR, and confirm CI, CodeQL and gitleaks are green. Then merge (Phase 0 exit).
- [ ] The landing CTA links to `/demo`, which 404s until Phase 2 (T2.9).
- [ ] Before Phase 6: re-verify every free-tier limit (TECH_STACK §9) and current Claude model IDs.
- [ ] Optional: rename the local folder `GrayMatter AI Interviewer` → `Nerkaanal AI Interviewer`. Close editors first; the git history is unaffected.
