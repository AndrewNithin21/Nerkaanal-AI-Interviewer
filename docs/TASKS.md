# Nerkaanal AI — Development Roadmap & Tasks

| Field | Value |
|---|---|
| Status | Living document — updated in every PR that completes a task |
| Last updated | 2026-12-02 |
| Related | [PRD](PRD.md) · [ACCEPTANCE_CRITERIA](ACCEPTANCE_CRITERIA.md) · [ROADMAP](../ROADMAP.md) |

**Format:** `- [ ] T<phase>.<n> Task — est · deps · ACs`
- **Estimates** are in ideal dev-days (d) for one developer working with an AI pair.
- Each task maps to one GitHub issue (label `phase:N`, `epic:<name>`). Most tasks are ~1 PR.
- Every phase ends **deployed and demoable** (from Phase 6 onward, to production).

## Overview

| Phase | Name | Est. | Release | Outcome |
|---|---|---|---|---|
| S | Specification pack | 2 d | — | All spec docs reviewed and approved |
| 0 | Foundations | 3 d | R1 | Monorepo, tooling, CI, local stack running |
| 1 | Text-mode interviewer core | 7 d | R1 | Full text interview with an adaptive LangGraph agent |
| 2 | Setup, auth and RAG | 5 d | R1 | JD/résumé personalization, question bank, auth, demo presets |
| 3 | Evaluation and report | 6 d | R1 | Evidence-linked scorecard + eval harness in CI |
| 4 | Real-time voice | 7 d | R1 | LiveKit voice interview with barge-in, captions, HUD |
| 5 | Live coding round | 5 d | R1 | Monaco + Judge0 + AI-aware coding stage |
| 6 | Production deploy and hardening | 4 d | R1 | Public live demo, budget guard, observability |
| 7 | Wow layer | 8 d | R2 | Brain panel, personas, replay, recruiter workspace, PDF, sharing |
| 8 | System design round | 3 d | R2 | Whiteboard + vision critique |
| 9 | Polish and storytelling | 4 d | R2 | Docs site, model card, load test, demo video, launch |
| | **Total** | **~54 d** | | |

---

## Phase S — Specification pack
- [x] S.1 PRD — `docs/PRD.md`
- [x] S.2 User flows — `docs/USER_FLOWS.md`
- [x] S.3 Design guidelines — `docs/DESIGN.md`
- [x] S.4 Tech stack — `docs/TECH_STACK.md`
- [x] S.5 Architecture + ADRs 0001–0008
- [x] S.6 Database schema
- [x] S.7 API documentation
- [x] S.8 Acceptance criteria and Definition of Done
- [x] S.9 Tasks / roadmap (this file + `ROADMAP.md`)
- [x] S.10 README skeleton + `.env.example`
- [x] S.11 Final review and approval → commit `docs: specification pack v1`

## Phase 0 — Foundations (3 d)
**Epic: repo-setup**
- [x] T0.1 Fix `.gitignore` for the monorepo. The current Python template ignores `lib/`, which would hide `apps/web/lib`. Add Node, Next.js and IDE entries. — 0.1 d
- [x] T0.2 Scaffold the monorepo layout (`apps/web`, `apps/api`, `apps/agent`, `packages/core`, `evals`, `data`, `infra`, `docs`) — 0.5 d · T0.1
- [x] T0.3 Set up the uv workspace (Python 3.12) and the pnpm workspace. Pin versions with lockfiles. — 0.25 d · T0.2
- [x] T0.4 Configure the tooling: Ruff, mypy strict, ESLint, Prettier, pre-commit, Conventional Commits hook, gitleaks — 0.5 d · T0.3 · AC NFR-MAINT-02
- [x] T0.5 `Makefile`: `dev`, `test`, `lint`, `typecheck`, `evals`, `seed`, `gen-client`, `migrate` — 0.25 d
- [x] T0.6 docker-compose with Postgres+pgvector, Redis, S3 (SeaweedFS; MinIO images are no longer published) and `livekit-server --dev`. Add health checks. — 0.5 d
- [x] T0.7 FastAPI skeleton: settings, structlog, `/healthz` `/readyz`, problem+json error handler, request-ID middleware — 0.5 d
- [x] T0.8 Next.js skeleton with design tokens (DESIGN §3), fonts, shadcn/ui init, light/dark theme, and a placeholder landing page — 0.5 d
- [x] T0.9 GitHub Actions `ci.yml` with path filters: lint, typecheck and test for Python and JS. Add CodeQL and Dependabot. (release-please was added, then removed: the project is too small for release PRs.) — 0.5 d · AC NFR-SEC-02
- [x] T0.10 Community files: LICENSE (MIT), CONTRIBUTING, CODE_OF_CONDUCT, SECURITY, issue/PR templates (the PR template asks for AC IDs), CODEOWNERS — 0.25 d

**Exit:** `make dev` starts everything locally and CI is green on `main`.

## Phase 1 — Text-mode interviewer core (7 d)
**Epic: core-domain**
- [x] T1.1 `nerkaanal_core.domain` Pydantic models and enums. `ports/` interfaces: LLM, Embeddings, Store, EventBus, Clock, CodeRunner. — 0.5 d
- [x] T1.2 SQLAlchemy models + the first Alembic migration for users, guest_sessions, interviews, turns, llm_calls and latency_samples. — 0.75 d · AC NFR-MAINT-04 (migration test)

**Epic: llm-gateway**
- [x] T1.3 `LLMGateway` (LiteLLM): `stream()`, `structured()`, task routing from config, timeouts, fallback chain, circuit breaker — 1 d · AC NFR-REL-01
- [x] T1.4 Metering to `llm_calls` + the Langfuse integration + a PII redaction filter — 0.5 d · AC NFR-COST-03, NFR-RAI-05
- [x] T1.5 Prompt registry: Jinja templates with YAML metadata (name, version), a loader, and snapshot tests — 0.5 d · AC NFR-MAINT-03
- [x] T1.6 `FakeLLM` adapter for deterministic tests — 0.25 d

**Epic: interview-engine**
- [x] T1.7 `InterviewState` + LangGraph stage graph + deterministic router (all actions) — 1.5 d · AC FR-AGENT-01.1, FR-AGENT-04.1
- [x] T1.8 Timekeeper (stage and total budgets, graceful close) — 0.5 d · AC FR-AGENT-04.1
- [x] T1.9 Turn analyzer (async structured call → coverage, probe, difficulty) — 1 d · AC FR-AGENT-02/03/05
- [x] T1.10 Guardrails: input delimiting, injection classifier, banned-topic filter — 0.5 d · AC FR-AGENT-06.*
- [x] T1.11 State checkpointing: Redis hot store + Postgres snapshot; resume — 0.5 d · AC NFR-REL-02

**Epic: text-mode-ui**
- [x] T1.12 API: create interview (fixed hardcoded plan for now), `/start` (text), `/messages` SSE, `/end`, `/transcript` — 1 d · AC FR-VOICE-06.1
- [x] T1.13 Web: minimal interview room in text mode (stage bar, streaming transcript, end button) — 1 d

**Epic: real-model-check**
- [ ] T1.14 Real-model smoke test of `turn` and `analyze` through LiteLLM: one full text interview with a real key, checking structured output, reply quality and time to first token. Needs the owner's API key and a small spend; do it before Phase 2. — 0.25 d

**Exit:** a full text interview runs locally end to end, with unit tests covering every graph transition.

## Phase 2 — Setup, auth and RAG (5 d)
**Epic: auth**
- [ ] T2.1 Clerk on web + JWT verification in the API, the `users` sync (first-login upsert), and a role guard dependency — 0.75 d · AC FR-ACC-02.1, FR-ACC-03.1
- [ ] T2.2 Guest sessions: Turnstile check, signed guest token, `/demo/sessions`, the claim-guest flow — 0.75 d · AC FR-ACC-01.1, UF-05

**Epic: knowledge**
- [ ] T2.3 Competencies + rubrics (anchored 1–5) YAML for the AI/Data/ML engineer roles, plus behavioral competencies — 1 d
- [ ] T2.4 Question bank YAML (≥ 40 questions per role family, across levels) + an embeddings adapter + an idempotent `make seed` — 1 d · AC FR-AGENT-08.1
- [ ] T2.5 Retrieval: pgvector HNSW + filters + MMR diversity — 0.5 d

**Epic: setup**
- [ ] T2.6 Résumé upload to R2 (SeaweedFS locally), validation, parse job (ARQ), highlights — 0.75 d · AC FR-SETUP-03.*
- [ ] T2.7 JD → competency matrix extraction endpoint — 0.5 d · AC FR-SETUP-02.*
- [ ] T2.8 Planner job (matrix + résumé → plan) and frozen plans for the 3 demo presets — 0.75 d · AC FR-SETUP-04.*, FR-ACC-01.2
- [ ] T2.9 Web: 4-step setup wizard, consent screen, plan preview; landing "Try a demo" preset picker — 1 d · AC FR-SETUP-01/07
- [ ] T2.10 Playwright + `@axe-core/playwright` in CI: end-to-end tests for the text interview and the setup flow, with no serious or critical axe violations, plus a manual keyboard and screen-reader pass recorded in the PR. — 0.75 d · T2.9 · AC FR-VOICE-06.1 (text interview without coding), NFR-A11Y-01 (pages built so far)

**Exit:** a signed-in user gets a personalized interview, and a guest can start a preset demo in text mode.

## Phase 3 — Evaluation and report (6 d)
**Epic: evaluator**
- [ ] T3.1 Migration for evaluations, evidence and reports — 0.25 d
- [ ] T3.2 Evaluation pipeline job: redact → segment → per-competency scoring (parallel) — 1.25 d · AC FR-EVAL-01.1
- [ ] T3.3 Evidence validator + re-score loop + `insufficient_evidence` — 0.5 d · AC FR-EVAL-02.*
- [ ] T3.4 Aggregation, confidence, verdict (readiness vs. recommendation), coding-score formula — 0.5 d · AC FR-EVAL-03.1, FR-EVAL-08.1
- [ ] T3.5 Report writer + study plan generation — 0.5 d · AC FR-EVAL-03.2
- [ ] T3.6 `/events` SSE progress + `/report` endpoint — 0.5 d · AC FR-EVAL-04.1

**Epic: evals**
- [ ] T3.7 Golden dataset: 30 labeled transcripts (3 roles × 5 quality tiers × 2), with a labeling guide — 1.5 d
- [ ] T3.8 Eval harness + suites (agreement, consistency, evidence validity, injection, interviewer behavior with a simulated candidate) + PR comment workflow `evals.yml` — 1 d · §4 thresholds

**Epic: report-ui**
- [ ] T3.9 Report page: readiness banner, radar, competency cards, evidence chips, study plan, disclaimer; progress step list — 1 d

**Exit:** each finished interview produces an evidence-linked report, and the eval gates run in CI.

## Phase 4 — Real-time voice (7 d)
**Epic: agent**
- [ ] T4.1 LiveKit agent worker scaffold, dispatch via room metadata, internal context endpoint — 0.75 d
- [ ] T4.2 Pipeline: Silero VAD + turn detector + Deepgram STT + Cartesia TTS; `llm_node` → `InterviewEngine` — 1.5 d · AC FR-VOICE-01/02/04
- [ ] T4.3 Barge-in handling + `interrupted` turns + "repeat" / "need a moment" behaviors — 0.75 d · AC FR-VOICE-03/05
- [ ] T4.4 Redis Streams event publishing + worker persister consumer group — 0.75 d
- [ ] T4.5 Data channel protocol (`nk.*` topics) — 0.5 d
- [ ] T4.6 Latency instrumentation → `latency_samples` + `nk.latency` — 0.5 d · AC FR-VOICE-09.1
- [ ] T4.7 Reconnect and agent-restart recovery from the checkpoint — 0.75 d · AC FR-VOICE-07.*
- [ ] T4.8 Degradation: STT/TTS failure → text mode signals — 0.5 d · AC NFR-REL-04
- [ ] T4.9 Recording to R2 (if consented) — 0.5 d · AC FR-VOICE-08.1, FR-SETUP-07.2

**Epic: voice-ui**
- [ ] T4.10 Device check page; interview room voice mode: `VoiceOrb` (all states), captions, controls, keyboard shortcuts; Latency HUD — 1.5 d · AC FR-SETUP-06.1, NFR-A11Y-*
- [ ] T4.11 Voice smoke test: scripted audio injected into a room; latency report — 0.5 d · AC FR-VOICE-01.2

**Exit:** a natural voice interview works locally with LiveKit Cloud. Latency is measured.

## Phase 5 — Live coding round (5 d)
- [ ] T5.1 Migration for coding_problems, code_snapshots and code_runs; seed ≥ 12 problems (Python/SQL focus, tagged by role) — 1 d
- [ ] T5.2 `CodeRunner` port + Judge0 adapter (+ a local Docker Judge0 option), SQL problem harness — 1 d · AC FR-CODE-02.*, FR-CODE-03.2
- [ ] T5.3 Run/submit endpoints with hidden tests attached server-side, rate limits — 0.5 d · AC FR-CODE-03.1
- [ ] T5.4 Snapshot endpoint + debounce + Redis publish to the agent; code context summarization — 0.5 d · AC FR-CODE-04/06
- [ ] T5.5 Stuck detector + hint ladder — 0.5 d · AC FR-CODE-05.1
- [ ] T5.6 Web: `CodeWorkspace` (Monaco, language switch, Run/Submit, `TestResultsDrawer`), split layout — 1.25 d · AC FR-CODE-01.1
- [ ] T5.7 Coding signals into the evaluator + report coding section — 0.25 d

**Exit:** the interview includes a coding stage the AI can see and discuss.

## Phase 6 — Production deploy and hardening (4 d)
- [ ] T6.1 Re-verify the free-tier limits. Provision Neon, Upstash, R2, Clerk prod, LiveKit Cloud, Judge0 RapidAPI, Langfuse, Sentry and Grafana Cloud. — 0.5 d
- [ ] T6.2 Dockerfiles (multi-stage, non-root). Deploy the API and worker to Render/Koyeb, the agent to LiveKit Cloud and the web app to Vercel. — 1 d
- [ ] T6.3 `deploy.yml`: test → evals → migrate → deploy. Vercel previews + Neon branch per PR. — 0.5 d
- [ ] T6.4 Budget guard, rate limits, demo 5-min cap, kill switch, keep-warm cron — 0.5 d · AC NFR-COST-02, NFR-SEC-04, FR-ACC-01.3
- [ ] T6.5 OTel tracing end to end + Grafana dashboards + alerts; Sentry releases — 0.75 d · AC NFR-OBS-*
- [ ] T6.6 Security headers, CORS, authz test matrix, retention purge jobs, account deletion and export — 0.5 d · AC NFR-SEC-*, FR-ACC-05.*, NFR-RAI-01
- [ ] T6.7 Admin dashboard (cost, latency, errors, budget) — 0.25 d · AC FR-ACC-06.1
- [ ] T6.8 Fail-safe deploy settings: `APP_ENV` must be set explicitly (no `local` default in deployed images), and `MOCK_PROVIDERS=true` is refused outside local/test. — 0.25 d · T6.2
- [ ] T6.9 `Idempotency-Key` on `POST /interviews`, `/start`, `/code/run`, `/code/submit` and `/end` (API_DOCUMENTATION §1 conventions) — 0.5 d

**Exit = R1 release:** public URL live, all R1 Must ACs pass, tag `v1.0.0`.

## Phase 7 — Wow layer (8 d)
- [ ] T7.1 Interviewer's Brain panel (`nk.brain` → `BrainPanel`) — 1 d · AC FR-AGENT-09.1
- [ ] T7.2 Personas: 3 persona prompt overlays + voices — 0.75 d · AC FR-SETUP-05.1
- [ ] T7.3 Session replay: audio + synced transcript + code timeline; evidence-chip seek — 1.5 d · AC FR-EVAL-05.1
- [ ] T7.4 Share links + public report view — 0.5 d · AC FR-EVAL-07.1
- [ ] T7.5 PDF export (WeasyPrint) — 0.75 d · AC FR-EVAL-06.1
- [ ] T7.6 Recruiter workspace: orgs, job profiles, invites, pipeline, compare, human reviews — 2.5 d · AC FR-REC-*
- [ ] T7.7 Integrity signals — 0.5 d · AC FR-INT-*
- [ ] T7.8 Candidate history + progress trend — 0.5 d · AC FR-ACC-04.1

## Phase 8 — System design round (3 d)
- [ ] T8.1 Excalidraw stage UI + autosave + snapshot images to R2 — 1 d · AC FR-SD-01.1
- [ ] T8.2 Vision critique loop (periodic diagram summary → agent context) — 1.25 d · AC FR-SD-02.1
- [ ] T8.3 Role-specific design prompts (ML system, data pipeline, LLM/RAG app); diagram evidence in the report — 0.75 d · AC FR-SD-03.1

## Phase 9 — Polish and storytelling (4 d)
- [ ] T9.1 MkDocs Material site on GitHub Pages (all docs, diagrams) — 0.5 d
- [ ] T9.2 Fairness eval + `MODEL_CARD.md` + `RESPONSIBLE_AI.md` — 1 d · AC NFR-RAI-03
- [ ] T9.3 k6 load test + voice latency report published in `docs/` — 0.5 d · AC NFR-PERF-02
- [ ] T9.4 Landing page final (product video, "Under the hood" section with live eval and latency numbers), Lighthouse ≥ 95 — 1 d · AC NFR-PERF-03
- [ ] T9.5 README final (GIFs, screenshots, badges), 90-second demo video, blog/LinkedIn write-up — 1 d
- [ ] T9.6 Optional extras (R2 Could): multilingual (FR-VOICE-10), BYOK (FR-ACC-07)

**Exit = R2 release:** tag `v2.0.0` and announce.

---

## Backlog (R3 / ideas)
- ATS integrations (Greenhouse, Lever) and outbound webhooks
- Custom rubric builder for orgs; multi-rater calibration
- "Reverse mode": the AI plays the candidate so you can train as an interviewer
- In-browser Pyodide for instant Python runs
- Terraform IaC; self-hosted LiveKit option
- Mobile-optimized voice-only practice
