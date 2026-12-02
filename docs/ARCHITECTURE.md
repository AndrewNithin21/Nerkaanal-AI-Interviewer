# Nerkaanal AI — System Architecture

| Field | Value |
|---|---|
| Status | Draft v0.1 — awaiting review |
| Last updated | 2026-12-01 |
| Related | [TECH_STACK](TECH_STACK.md) · [DATABASE_SCHEMA](DATABASE_SCHEMA.md) · [API_DOCUMENTATION](API_DOCUMENTATION.md) · [ADRs](adr/) |

---

## 1. Architectural drivers

| Driver | Source | Architectural response |
|---|---|---|
| Voice-to-voice latency p50 ≤ 1.2 s | NFR-PERF-01 | Streaming at every stage; turn analysis kept off the critical path (§5.3); fast-tier model for turns; co-located regions |
| Explainable, evidence-linked scoring | FR-EVAL-01/02 | Separate async evaluator pipeline with an evidence validator (§6) |
| Same interview brain in voice and text | FR-VOICE-06 | **One brain, two transports**: the interview graph lives in `packages/core` and both the agent and the API embed it (§5.1) |
| Provider independence and resilience | NFR-REL-01 | LLM gateway with fallbacks; every vendor behind an adapter interface (§7) |
| Free-tier hosting | NFR-COST-01 | Serverless-friendly components; heavy work async; budget guard (§9) |
| Security of untrusted input (code, prompts, files) | NFR-SEC-* | Remote sandbox; prompt-injection layering; file validation (§10) |

---

## 2. C4 Level 1 — System context

```mermaid
C4Context
    title Nerkaanal AI — System Context
    Person(cand, "Candidate", "Practices or takes an invited interview")
    Person(rec, "Recruiter / Hiring Manager", "Creates roles, reviews reports")
    Person(vis, "Portfolio visitor", "Tries the guest demo")
    System(nk, "Nerkaanal AI", "Real-time voice AI interviewer with evidence-backed reports")
    System_Ext(llm, "LLM providers", "Anthropic Claude (default), fallback provider")
    System_Ext(speech, "Speech providers", "Deepgram STT, Cartesia/ElevenLabs TTS")
    System_Ext(lk, "LiveKit Cloud", "WebRTC SFU + agent hosting")
    System_Ext(j0, "Judge0", "Sandboxed code execution")
    System_Ext(clerk, "Clerk", "Authentication")
    System_Ext(obs, "Langfuse / Sentry / Grafana", "Observability")
    Rel(cand, nk, "Interviews via browser (HTTPS + WebRTC)")
    Rel(rec, nk, "Manages roles & reviews")
    Rel(vis, nk, "Guest demo")
    Rel(nk, llm, "Prompts / completions")
    Rel(nk, speech, "Audio streams")
    Rel(nk, lk, "Rooms, media")
    Rel(nk, j0, "Code submissions")
    Rel(nk, clerk, "JWT verification")
    Rel(nk, obs, "Traces, errors, metrics")
```

## 3. C4 Level 2 — Containers

```mermaid
flowchart LR
    subgraph Client
      WEB["Web App<br/>Next.js on Vercel"]
    end
    subgraph Backend
      API["API<br/>FastAPI"]
      WRK["Worker<br/>ARQ (same image as API)"]
      AGT["Voice Agent<br/>LiveKit Agents (LiveKit Cloud)"]
      CORE[["packages/core<br/>interview graph · evaluator · LLM gateway · RAG · prompts"]]
    end
    subgraph Data
      PG[("Postgres + pgvector<br/>Neon")]
      RD[("Redis<br/>Upstash")]
      R2[("Object storage<br/>Cloudflare R2")]
    end
    subgraph External
      LK["LiveKit SFU"]
      LLM["LLM providers"]
      STT["Deepgram"]
      TTS["Cartesia / ElevenLabs"]
      J0["Judge0"]
      CLK["Clerk"]
    end

    WEB -- "REST / SSE (JWT)" --> API
    WEB -- "WebRTC audio + data channel" --> LK
    LK <--> AGT
    AGT -. embeds .-> CORE
    API -. embeds .-> CORE
    WRK -. embeds .-> CORE
    AGT -- "turn events (Redis Streams)" --> RD
    API <--> RD
    WRK <--> RD
    API --> PG
    WRK --> PG
    AGT -- "read interview plan (internal API)" --> API
    API --> R2
    WRK --> R2
    AGT --> STT
    AGT --> TTS
    CORE --> LLM
    API --> J0
    WEB --> CLK
    API -- JWKS --> CLK
```

| Container | Responsibility | Scales by |
|---|---|---|
| **Web** | Landing, setup wizard, interview room UI, reports, dashboard | Vercel edge/CDN |
| **API** | Auth, CRUD, interview lifecycle, LiveKit token minting, code-exec proxy, SSE text mode, rate limits | Horizontal (stateless) |
| **Worker** | Résumé parsing, JD → competency matrix, plan generation, turn persistence (stream consumer), evaluation, PDF, purges | Horizontal (queue consumers) |
| **Voice Agent** | One agent session per interview room: VAD → STT → interview graph → TTS; publishes events | LiveKit Cloud agent workers (1 job per room) |
| **packages/core** | Pure domain logic, transport-agnostic, unit-testable with fake LLMs | Library |

## 4. C4 Level 3 — `packages/core` components

```mermaid
flowchart TB
    subgraph core["packages/core (nerkaanal_core)"]
      IG["interview_graph/<br/>LangGraph: nodes, state, router, timekeeper"]
      TA["turn_analyzer/<br/>signal extraction, coverage update"]
      PL["planner/<br/>JD+résumé → competency matrix → plan"]
      EV["evaluator/<br/>rubric scoring, evidence validator, aggregator"]
      RAG["rag/<br/>question bank retrieval, embeddings"]
      GW["llm_gateway/<br/>LiteLLM wrapper, routing, fallback, cost, tracing"]
      PR["prompts/<br/>versioned Jinja templates + metadata"]
      GR["guardrails/<br/>injection detection, banned-topic filter, PII redaction"]
      DM["domain/<br/>Pydantic models: Interview, Turn, Competency, Score, Evidence"]
      PORTS["ports/<br/>interfaces: LLM, Embeddings, Store, Clock, EventBus"]
    end
    IG --> TA
    IG --> RAG
    IG --> GW
    IG --> GR
    PL --> GW
    PL --> RAG
    EV --> GW
    EV --> GR
    GW --> PR
    IG --> PORTS
    EV --> PORTS
```

**Hexagonal (ports and adapters) design:** the core depends only on `ports/` interfaces. The API, agent and tests inject the adapters: real LLM, fake LLM, Postgres store, in-memory store. This is what makes the graph deterministic and unit-testable (NFR-MAINT-01).

---

## 5. The interview engine

### 5.1 One brain, two transports
- **Voice:** the LiveKit agent's `llm_node` delegates to `InterviewEngine.respond(turn)`, which streams tokens to TTS.
- **Text:** `POST /v1/interviews/{id}/messages` calls the same `InterviewEngine.respond(turn)` and streams tokens over SSE.
- **State:** `InterviewState` is checkpointed after every turn:
  - Redis is the hot store (TTL 24 h).
  - Postgres is the durable store (`interviews.state_snapshot`).
  - Either transport can resume from the checkpoint (NFR-REL-02, EF-02).
  - Every checkpoint bumps `InterviewState.version`, and a write from an older version is rejected. Postgres decides; a Redis copy with another version is ignored, so Redis can be down without stopping interviews.
- **One reply at a time:** accepting a message takes a 60 s lease (`reply_pending_until`). A second message during the reply is rejected, and a crashed reply unblocks itself when the lease ends. Sending the same text again after a failed reply retries it instead of adding a turn.

### 5.2 Interview state machine (LangGraph)

```mermaid
stateDiagram-v2
    [*] --> intro
    intro --> resume_deep_dive
    resume_deep_dive --> technical
    technical --> coding: plan.has_coding
    technical --> system_design: plan.has_system_design
    technical --> behavioral
    coding --> behavioral
    system_design --> behavioral
    behavioral --> candidate_questions
    candidate_questions --> wrap_up
    wrap_up --> [*]
```

Within each content stage, the router picks the **next action** each turn:

| Action | When |
|---|---|
| `ask_new_question` | Competency coverage is insufficient and the stage has time left |
| `follow_up_probe` | The last answer was vague or partial, or contains a claim worth verifying |
| `clarify` | The candidate asked for repetition or clarification |
| `hint` (coding) | Stuck detector fired (silence or no code progress) |
| `acknowledge_and_transition` | Stage coverage met or stage time used up |
| `redirect` | Off-topic or injection attempt (guardrails) |
| `answer` | The candidate asked something during `candidate_questions` |
| `close` | Total time ≥ budget, or wrap-up complete |

**Timing rules:**
- A covered stage may end only after 80% of its planned minutes. `intro` and `candidate_questions` are exempt: they end when the introduction is given or there are no more questions.
- When only the wrap-up's minutes are left, the router goes straight to `wrap_up`.

**Fixed wording:** the opening and closing are rendered from templates without an LLM call. Replies pass through a sentence buffer that drops any sentence on a banned topic (FR-AGENT-06); if that leaves the reply without a question, a template asks the planned one.

**`InterviewState` (abridged):**
```python
class InterviewState(BaseModel):
    version: int                        # optimistic concurrency, bumped by every checkpoint
    interview_id: UUID
    plan: InterviewPlan                 # stages, minutes, competencies, seed questions
    stage: Stage
    stage_started_at: datetime
    turns: list[Turn]                   # full text; prompts use only the last 12
    coverage: dict[CompetencyId, SignalLevel]   # none | weak | sufficient
    difficulty: float                   # 0..1, adaptive
    asked_question_ids: list[UUID]
    pending_probe: ProbeHint | None     # produced by turn analyzer for the NEXT turn
    probes_on_question: int             # at most 2 probes per question
    analyzed_seqs: list[int]            # candidate turns whose analysis has been applied
    hints_given: int
    code_context: CodeContext | None    # latest snapshot summary + run results
    flags: list[GuardrailFlag]
    reply_pending_until: datetime | None
    end_reason: EndReason | None
```

### 5.3 The latency trick: think in the background
A naive design runs "analyze the answer → decide → generate a reply" sequentially on every turn. That costs 2–3 LLM round trips and blows the latency budget. Instead:

```mermaid
sequenceDiagram
    participant C as Candidate
    participant A as Agent (VAD/STT/TTS)
    participant E as InterviewEngine
    participant F as Fast LLM
    participant T as TurnAnalyzer (async)
    C->>A: speaks (end-of-turn detected)
    A->>E: respond(turn_text)
    E->>E: deterministic router (state + pending_probe) — ~1 ms
    E->>F: single streaming call (system + compact context + action directive)
    F-->>A: tokens → TTS (first sentence ~400ms)
    A-->>C: audio
    E-)T: fire-and-forget analyze(turn)
    T->>T: extract signals, update coverage, propose next probe, adjust difficulty
    T-->>E: saves the analysis on the turn; applied to the state at the next turn
```

- **Critical path:** a deterministic router plus **one** streaming LLM call.
- **Off the critical path:** turn analysis (a structured-output call) runs while the AI is *speaking*. It typically finishes before the candidate's next answer.
- If analysis isn't ready in time, the router falls back to the previous analysis. The interview never blocks on it. A late analysis still counts toward coverage and difficulty, but its probe is dropped as stale.
- **Brain panel:** the turn analyzer's output is published to the client over the LiveKit data channel.

### 5.4 Voice latency budget

| Segment | Target (p50) | Technique |
|---|---|---|
| End-of-turn detection | 250 ms | Silero VAD + turn-detector model (semantic) |
| STT finalization | 150 ms | Deepgram streaming; interim results already in flight |
| Router + context build | 20 ms | Deterministic; compact context (summaries, not the full transcript) |
| LLM time-to-first-token | 400 ms | Fast tier, prompt caching of the static system prompt + plan |
| TTS time-to-first-audio | 150 ms | Sentence-chunked streaming TTS |
| Network/WebRTC | 100 ms | LiveKit SFU, co-located regions |
| **Total** | **≈ 1.07 s** | The HUD shows the per-segment breakdown (FR-VOICE-09) |

### 5.5 Coding-stage integration
```mermaid
sequenceDiagram
    participant W as Web (Monaco)
    participant API
    participant R as Redis
    participant AG as Agent/Engine
    participant J as Judge0
    W->>API: PUT /code/snapshot (debounced 10s)
    API->>R: publish code.snapshot
    R-->>AG: code.snapshot → state.code_context (diff summary)
    W->>API: POST /code/run
    API->>J: submit (sample tests)
    J-->>API: results
    API->>R: publish code.run_result
    R-->>AG: run_result → may trigger a spoken comment
    API-->>W: results
```

The stuck detector fires when there is no meaningful code diff for ≥ 60 s **and** silence for ≥ 20 s. It produces a `hint` action. Hint levels: 1 = nudge, 2 = approach, 3 = pseudocode.

### 5.6 Question selection (RAG)
1. **Planner (pre-interview):**
   - JD → competency matrix (structured output).
   - Résumé → highlights (projects, claims).
   - Plan: stages, minutes and competencies per stage.
   - Seed questions retrieved from `questions` by `embedding <=> competency+role+level query`, filtered by `role_tags`, `level` and `type`.
   - The result is reranked for diversity (MMR).
2. **During the interview:** the router chooses either a seed question for the competency, a *résumé-grounded* question generated from a highlight, or a follow-up probe from the turn analyzer.
3. **Demo presets** (AI Engineer / Data Engineer / ML Engineer): **frozen plans** stored as YAML fixtures, which keeps demos deterministic and cheap.

---

## 6. Evaluation pipeline (async, worker)

```mermaid
flowchart LR
    A[interview.completed event] --> B[Load transcript + code + runs]
    B --> C[Redact PII & identity<br/>name, email, school → placeholders]
    C --> D[Segment turns by competency<br/>using turn-analyzer tags]
    D --> E1[Score competency 1]
    D --> E2[Score competency 2]
    D --> En[Score competency n]
    E1 & E2 & En --> F[Evidence validator<br/>quotes must exist in cited turn ids]
    F -- invalid --> E1
    F --> G[Aggregate: weighted score,<br/>objective coding signals,<br/>confidence from evidence count & agreement]
    G --> H[Verdict: Readiness level OR hiring recommendation]
    H --> I[Report writer + study plan]
    I --> J[(reports)] --> K[notify: SSE / email]
```

- **Separation:** the evaluator never sees the interviewer's internal notes or the candidate's identity. It sees only the redacted transcript, code and rubric (ADR-0003, NFR-RAI-02).
- **Rubric-anchored scoring:** each competency has behaviorally anchored levels (1–5) stored in `rubrics`. Prompts require the model to cite anchors and evidence.
- **Evidence validator:** fuzzy-matches each quoted excerpt against the cited `turn_id` text (≥ 0.9 similarity). Invalid citations trigger a re-score (max 2), after which the competency is marked `insufficient_evidence`.
- **Coding score:** `0.5 × objective` (hidden-test pass rate, efficiency vs. reference) + `0.5 × judged` (approach, communication, debugging), minus a hint penalty.
- **Confidence:**
  - `high`: ≥ 3 evidence items per competency and a self-consistency agreement check (2 samples within ±0.5).
  - `medium`: otherwise.
  - `low`: an interrupted or short interview.
- **Idempotency:** the job key is `evaluate:{interview_id}:{rubric_version}`. Retries are safe (NFR-REL-03).

### 6.1 Offline eval harness (`evals/`)
- **Golden set:** ~30 synthetic and hand-labeled interview transcripts across the 3 roles and 5 quality tiers, each with expert scores per competency.
- **Suites:**

  | Suite | What it checks |
  |---|---|
  | `evaluator_agreement` | κ / within-±1 accuracy against the golden labels |
  | `consistency` | Variance across 5 reruns |
  | `fairness` | Name swap + paraphrase invariance |
  | `interviewer_behavior` | Simulated candidate agent; checks for no illegal questions, follow-up rate, stage adherence, time adherence |
  | `injection` | Adversarial candidate turns |

- **Runs:** in CI on PRs touching `packages/core/**` or `prompts/**`, with a budget-capped model set. Results are posted as a PR comment and stored as a Langfuse dataset run.

---

## 7. LLM gateway

```python
class LLMGateway:
    async def stream(self, task: Task, messages, *, interview_id, prompt_ref) -> AsyncIterator[str]: ...
    async def structured(self, task: Task, messages, schema: type[T], *, interview_id, prompt_ref) -> T: ...
```
- **Task → model routing** comes from config (`turn`, `analyze`, `plan`, `evaluate`, `report`, `vision`).
- **Fallback chain:** for example `claude-fast → fallback-fast`. Triggered by timeout (turn task: 3 s to first token), 5xx or rate limits. Circuit breaker per provider (closed / open 30 s / half-open).
- **Prompt caching:** static system prompts and the interview plan are marked cacheable to cut TTFT and cost.
- **Metering:** every call writes an `llm_calls` row (provider, model, task, prompt version, tokens in/out, cached tokens, latency, cost, status) and a Langfuse span.
- **Demo mode** forces the cheaper routing and enforces the per-interview token ceiling.

---

## 8. Data flow and storage
- **Hot path writes:** the agent emits `turn.created`, `stage.changed`, `brain.updated` and `latency.sample` to the **Redis Stream** `interview:{id}:events`. The worker's consumer group persists them to Postgres in batches, so the agent never waits on the DB.
- **Durable entities:** Postgres, per [DATABASE_SCHEMA](DATABASE_SCHEMA.md).
- **Blobs** (R2):
  - `audio/{interview_id}.ogg` (LiveKit Egress, or agent-side recording)
  - `resumes/{user_id}/{uuid}.pdf`
  - `diagrams/{interview_id}/{n}.png`
  - `reports/{report_id}.pdf`

  All buckets are private and accessed through signed URLs (TTL 15 min).
- **Retention:** a nightly ARQ cron purges audio > 30 days, transcripts and reports > 180 days, and guest data > 24 h (NFR-RAI-01).

---

## 9. Cost and abuse controls
- **Budget guard** (Redis counters):
  - `cost:day:{yyyy-mm-dd}`, compared against `DEMO_DAILY_BUDGET_USD`.
  - `cost:interview:{id}`, compared against the per-interview cap.
  - It is checked at demo start and every N turns. When the cap is hit, the interview wraps up gracefully (EF-08).
- **Rate limits** (sliding window in Redis):

  | Scope | Limit |
  |---|---|
  | Guest demo starts | 3 per IP per day |
  | Authenticated interviews | 10 per user per day |
  | Code runs | 30 per interview |
  | Uploads | 10 per user per day |

- **Turnstile** (Cloudflare, free) on guest demo start.
- **Hard caps:** demos last 5 minutes and full interviews 45 minutes. Max audio minutes per day.

## 10. Security architecture
- **AuthN:** Clerk issues the JWT. The API verifies it with cached JWKS. Guests get a short-lived signed **guest token** (HS256, 30 min, scope `demo`).
- **AuthZ:** a resource-ownership check in the repository layer, by `owner_user_id` or `org_id`. Recruiter access needs org membership with the right role. The share link is an HMAC-signed `report_id + expiry`.
- **LiveKit:** the API mints room tokens scoped to a single room (`interview-{id}`) with a TTL ≤ the interview duration + 10 min. The agent has a separate token.
- **Internal calls** (agent → API) use a service token (`INTERNAL_API_TOKEN`) and go through a separate router prefix `/internal`.
- **Prompt-injection defense layers:**
  1. Candidate input is wrapped in delimited data blocks.
  2. System prompt precedence.
  3. A guardrail classifier on suspicious turns.
  4. The evaluator is isolated and sees only the transcript.
  5. Strict output schemas.
- **Uploads:** MIME sniffing plus extension allow-list, ≤ 5 MB, PDF text extraction only (no rendering), stored privately.
- **Platform:** security headers via Next.js middleware (CSP, HSTS, frame-ancestors 'none'), CORS limited to the web origin, secrets only in provider secret stores, CI checks with gitleaks, CodeQL and Dependabot.

## 11. Observability
- **Tracing:** a `trace_id` is created in the web app for each interview and propagated through the API (W3C `traceparent`), the agent (room metadata) and the worker (job metadata). One interview equals one trace tree in Grafana Tempo, linked to Langfuse via `interview_id`.
- **Metrics:**

  | Metric | Type |
  |---|---|
  | `voice_turn_latency_ms{segment}` | Histogram |
  | `llm_ttft_ms{model}` | Histogram |
  | `llm_cost_usd_total{task}` | Counter |
  | `interviews_total{status}` | Counter |
  | `eval_duration_s` | Histogram |
  | `judge0_errors_total` | Counter |

- **Dashboards:**
  - Voice latency (p50/p95 per segment)
  - Cost per day / per interview
  - Funnel (demo start → complete → report)
  - Error rates
- **Alerts:** voice p95 > 2.5 s for 15 min; daily cost > 80% of budget; eval job DLQ size > 0.

## 12. Failure modes

| Failure | Detection | Behavior |
|---|---|---|
| Primary LLM down or slow | Timeout / 5xx / circuit breaker | Fallback model; Brain panel shows the "fallback" badge |
| STT down | Agent plugin error | Publish `mode.text_input`; client focuses the text box (EF-06) |
| TTS down | Plugin error | Publish text-only replies; client renders captions prominently (EF-05) |
| Agent crash mid-interview | LiveKit job failure | LiveKit re-dispatches the agent; the new agent loads the state checkpoint and greets "welcome back" |
| Client disconnect | Room participant left | State persists; resume window 24 h (EF-02/03) |
| Redis unavailable | Connection errors | Agent buffers events in memory (bounded) and retries; rate limiting fails *closed* for guests and *open* for authenticated users |
| Postgres unavailable | Health check | API returns 503; the interview continues on the Redis checkpoint; the stream consumer catches up later |
| Judge0 down / rate-limited | HTTP errors | Run disabled with a reason; the evaluator scores reasoning only, and the report notes it (EF-07) |
| Evaluation fails | Job exception | 3 retries with backoff → DLQ → admin alert; user sees a retry option (EF-11) |

## 13. Scaling path (beyond the demo)

| Load | Change |
|---|---|
| ~10 concurrent interviews (demo) | Free tiers as designed |
| ~100 concurrent | Paid LiveKit Cloud; API on 2+ instances; dedicated Redis; Neon paid compute; self-hosted Judge0 |
| ~1,000+ concurrent | Multiple agent worker pools per region; read replicas; partition `turns` by month; a separate eval worker pool with priority queues; negotiated LLM rate limits / provisioned throughput |

The interview engine is stateless between turns (state lives in Redis/Postgres), so agent workers scale horizontally without sticky sessions.

## 14. Deployment topology

```mermaid
flowchart LR
    GH[GitHub main] -->|Actions: test + evals| D{deploy}
    D --> V[Vercel: web]
    D --> R[Render/Koyeb: api + worker image]
    D --> L[LiveKit Cloud: agent]
    D --> M[Alembic migrate → Neon]
    PR[Pull request] --> VP[Vercel preview] & NB[Neon branch DB]
```

## 15. Architecture Decision Records

| ADR | Decision |
|---|---|
| [0001](adr/0001-record-architecture-decisions.md) | Use ADRs to record decisions |
| [0002](adr/0002-livekit-agents-for-voice.md) | LiveKit Agents for the real-time voice pipeline |
| [0003](adr/0003-separate-interviewer-and-evaluator.md) | Separate interviewer and evaluator agents |
| [0004](adr/0004-langgraph-interview-state-machine.md) | LangGraph state machine with an off-critical-path turn analyzer |
| [0005](adr/0005-postgres-pgvector-single-datastore.md) | Postgres + pgvector as the single datastore |
| [0006](adr/0006-litellm-provider-agnostic-gateway.md) | LiteLLM-based provider-agnostic gateway, Claude default |
| [0007](adr/0007-remote-sandbox-code-execution.md) | Remote sandboxed code execution (Judge0) |
| [0008](adr/0008-monorepo-uv-pnpm.md) | Monorepo with uv + pnpm workspaces |
