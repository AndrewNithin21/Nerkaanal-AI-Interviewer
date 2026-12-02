# Nerkaanal AI — API Documentation

| Field | Value |
|---|---|
| Status | Draft v0.1 — **contract-first**: this document is the design; FastAPI's generated OpenAPI (`/docs`, `/openapi.json`) becomes the source of truth once implemented, and this file is kept in sync |
| Base URL | `https://api.<domain>/v1` (prod) · `http://localhost:8000/v1` (local) |
| Last updated | 2026-12-01 |
| Related | [ARCHITECTURE](ARCHITECTURE.md) · [DATABASE_SCHEMA](DATABASE_SCHEMA.md) · [ACCEPTANCE_CRITERIA](ACCEPTANCE_CRITERIA.md) |

---

## 1. Conventions

### 1.1 Authentication
| Caller | Header | Notes |
|---|---|---|
| Signed-in user | `Authorization: Bearer <Clerk session JWT>` | Verified via Clerk JWKS (cached) |
| Guest (demo) | `Authorization: Bearer <guest token>` | Issued by `POST /v1/demo/sessions`; HS256, 30 min, scope `demo`, bound to one interview |
| Share link viewer | none | Token in the path; read-only |
| Voice agent / worker | `Authorization: Bearer <INTERNAL_API_TOKEN>` | `/internal/*` routes only; not exposed publicly (network allow-list + token) |

### 1.2 Formats
- JSON bodies are `application/json; charset=utf-8`. Fields use `snake_case`. IDs are UUID strings and timestamps are RFC 3339 UTC.
- **Pagination:** cursor based. `?limit=20&cursor=<opaque>` → `{ "items": [...], "next_cursor": "..." | null }`.
- **Idempotency:** `Idempotency-Key: <uuid>` is supported (and recommended) on `POST /interviews`, `/start`, `/code/run`, `/code/submit` and `/end`. Replays within 24 h return the original response.
- **Versioning:** the URL prefix is `/v1`. Additive changes don't bump the version. Breaking changes go to `/v2`, with a 90-day deprecation period signaled by the `Deprecation` and `Sunset` headers.
- **Tracing:** clients may send `traceparent`. Every response includes `X-Request-ID`.

### 1.3 Errors — RFC 9457 `application/problem+json`
```json
{
  "type": "https://nerkaanal.dev/errors/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "You can start 3 demo interviews per day.",
  "request_id": "01JDX...",
  "retry_after_s": 3600
}
```

### 1.4 Rate limits
Responses include `RateLimit-Limit`, `RateLimit-Remaining` and `RateLimit-Reset`.

| Scope | Limit |
|---|---|
| `POST /demo/sessions` | 3 per IP per day |
| `POST /interviews` (authenticated) | 10 per user per day |
| `POST /code/run` + `/submit` | 30 per interview |
| `POST /resumes` | 10 per user per day |
| All other authenticated endpoints | 300 per user per minute |

---

## 2. Endpoint index

| Method | Path | Auth | Purpose | Req ID |
|---|---|---|---|---|
| GET | `/healthz`, `/readyz` | none | Liveness / readiness | — |
| GET | `/v1/presets` | none | Demo presets | FR-ACC-01 |
| POST | `/v1/demo/sessions` | none + Turnstile | Start a guest demo | FR-ACC-01 |
| GET | `/v1/me` | user | Current profile | FR-ACC-03 |
| PATCH | `/v1/me` | user | Update profile/role | FR-ACC-03 |
| GET | `/v1/me/export` | user | Data export (async → link) | FR-ACC-05 |
| DELETE | `/v1/me` | user | Delete account | FR-ACC-05 |
| POST | `/v1/me/claim-guest` | user | Claim a guest session | UF-05 |
| POST | `/v1/resumes` | user/guest | Upload a résumé | FR-SETUP-03 |
| GET | `/v1/resumes/{id}` | owner | Parsed résumé + highlights | FR-SETUP-03 |
| DELETE | `/v1/resumes/{id}` | owner | Delete a résumé | FR-ACC-05 |
| POST | `/v1/job-profiles/extract` | user | JD → competency matrix (sync, ≤ 10 s) | FR-SETUP-02 |
| POST/GET/PATCH/DELETE | `/v1/job-profiles[/{id}]` | user/org | Job profile CRUD | FR-REC-01 |
| POST | `/v1/interviews` | user/guest | Create an interview | FR-SETUP-01 |
| GET | `/v1/interviews` | user | List my interviews | FR-ACC-04 |
| GET | `/v1/interviews/{id}` | owner/org | Interview details + status | — |
| POST | `/v1/interviews/{id}/plan` | owner | Generate the plan (async, 202) | FR-SETUP-04 |
| PATCH | `/v1/interviews/{id}/plan` | owner | Edit the plan before start | FR-SETUP-04 |
| POST | `/v1/interviews/{id}/consent` | owner | Record consent | FR-SETUP-07 |
| POST | `/v1/interviews/{id}/start` | owner | Go live; returns LiveKit credentials | FR-VOICE-01 |
| POST | `/v1/interviews/{id}/messages` | owner | Text-mode turn (SSE stream) | FR-VOICE-06 |
| POST | `/v1/interviews/{id}/end` | owner | End the interview | — |
| POST | `/v1/interviews/{id}/resume` | owner | Resume after interruption | FR-VOICE-07 |
| GET | `/v1/interviews/{id}/events` | owner | SSE: status, report progress | FR-EVAL-04 |
| GET | `/v1/interviews/{id}/transcript` | owner/org | Turns with offsets | FR-EVAL-05 |
| GET | `/v1/interviews/{id}/replay` | owner/org | Signed audio URL + timelines | FR-EVAL-05 |
| DELETE | `/v1/interviews/{id}` | owner | Delete the interview | FR-ACC-05 |
| GET | `/v1/interviews/{id}/problem` | owner | Current coding problem (no hidden tests) | FR-CODE-01 |
| PUT | `/v1/interviews/{id}/code/snapshot` | owner | Save a code snapshot | FR-CODE-04/06 |
| POST | `/v1/interviews/{id}/code/run` | owner | Run sample tests | FR-CODE-02 |
| POST | `/v1/interviews/{id}/code/submit` | owner | Run hidden tests | FR-CODE-03 |
| PUT | `/v1/interviews/{id}/diagram` | owner | Save the whiteboard scene | FR-SD-01..03 |
| POST | `/v1/interviews/{id}/integrity-events` | owner | Batch integrity signals | FR-INT-01 |
| GET | `/v1/interviews/{id}/report` | owner/org | Report (verdict per mode) | FR-EVAL-03 |
| GET | `/v1/reports/{id}/pdf` | owner/org | PDF (signed redirect) | FR-EVAL-06 |
| POST | `/v1/reports/{id}/shares` | owner | Create a share link | FR-EVAL-07 |
| DELETE | `/v1/reports/{id}/shares/{share_id}` | owner | Revoke a share link | FR-EVAL-07 |
| GET | `/v1/shared/reports/{token}` | none | Public read-only report | FR-EVAL-07 |
| POST | `/v1/job-profiles/{id}/invites` | org recruiter | Invite candidates | FR-REC-02 |
| GET | `/v1/job-profiles/{id}/pipeline` | org | Pipeline dashboard data | FR-REC-03 |
| GET | `/v1/job-profiles/{id}/compare?ids=` | org | Compare 2–4 candidates | FR-REC-04 |
| GET | `/v1/invites/{token}` | none | Invite landing info | FR-REC-02 |
| POST | `/v1/invites/{token}/accept` | user | Accept → create interview | FR-REC-02 |
| POST | `/v1/interviews/{id}/reviews` | org | Human notes + decision | FR-REC-05 |
| GET | `/v1/admin/metrics` | admin | Usage, cost, latency | FR-ACC-06 |
| GET/PATCH | `/v1/admin/budget` | admin | Budget status / kill switch | NFR-COST-02 |
| POST | `/v1/admin/interviews/{id}/re-evaluate` | admin | Re-run evaluation | NFR-REL-03 |
| GET | `/internal/interviews/{id}/context` | internal | Agent bootstrap (plan, state) | — |
| POST | `/internal/interviews/{id}/lifecycle` | internal | Agent lifecycle callbacks | — |

---

**Implemented so far (Phase 1, text mode):** `POST /v1/interviews`, `GET /v1/interviews/{id}`, `/consent`, `/start`, `/messages`, `/end` and `/transcript`, plus the health checks. The rest of this document is the design for later phases. Until authentication ships (T2.1, T2.2):
- The `/v1/interviews` routes exist only when `APP_ENV` is `local` or `test`.
- `POST /interviews` accepts only `mode: practice`, `role_family: ai_engineer`, `type: mixed`, `language: en`, `voice_enabled: false` and a duration of 5, 15, 30 or 45 minutes. It attaches a fixed plan and returns `status: ready`.
- `/start` returns `livekit: null` (text mode) and both `features` as `false`.
- `Interview` includes `time_left_s`: the seconds left while live (negative once the time is up), otherwise `null`. Clients use it instead of their own clock.
- Not implemented yet: `Idempotency-Key` (T6.9), rate limits (T6.4), `brain.updated` (T7.1) and `/resume` (Phase 4). `/end` is idempotent by itself, and an interrupted text interview continues by sending the next message.

---

## 3. Key endpoint specifications

### 3.1 `POST /v1/demo/sessions`: start a guest demo
**Request**
```json
{ "preset": "ai_engineer", "turnstile_token": "0.xyz..." }
```
`preset` ∈ `ai_engineer | data_engineer | ml_engineer`.

**201 Response**
```json
{
  "guest_token": "eyJ...",
  "expires_at": "2026-12-01T10:30:00Z",
  "interview": { "id": "0193...", "status": "ready", "mode": "demo", "preset": "ai_engineer",
                 "config": { "duration_min": 5, "type": "mixed", "voice_enabled": true } }
}
```

**Errors**

| Status | Code | Meaning |
|---|---|---|
| 400 | `INVALID_PRESET` | Unknown preset |
| 403 | `TURNSTILE_FAILED` | Captcha check failed |
| 429 | `RATE_LIMITED` | Daily demo limit for this IP reached |
| 503 | `DEMO_BUDGET_EXHAUSTED` | Daily demo budget used up (EF-08) |

### 3.2 `POST /v1/interviews`: create an interview
**Request**
```json
{
  "mode": "practice",
  "job_profile_id": null,
  "resume_id": "0193...",
  "config": {
    "role_family": "ml_engineer",
    "seniority": "mid",
    "type": "mixed",
    "duration_min": 30,
    "persona": "mentor",
    "language": "en",
    "voice_enabled": true
  },
  "jd_text": "optional — if provided and no job_profile_id, a private profile is created"
}
```
**201 Response:** `Interview` (§4). `status = "draft"`.

### 3.3 `POST /v1/interviews/{id}/plan`: generate the plan
**202 Response**
```json
{ "job_id": "plan:0193...", "status": "planning" }
```
Progress arrives on `GET /events` (`plan.ready`). Afterwards, `GET /interviews/{id}` returns `plan`:
```json
{
  "plan_version": 1,
  "total_minutes": 30,
  "stages": [
    { "stage": "intro", "minutes": 2, "competencies": [] },
    { "stage": "resume_deep_dive", "minutes": 5, "competencies": ["ml_system_ownership"],
      "resume_highlights": ["hl_1", "hl_3"] },
    { "stage": "technical", "minutes": 10, "competencies": ["ml_fundamentals", "model_evaluation"],
      "seed_question_ids": ["...", "..."] },
    { "stage": "coding", "minutes": 8, "problem_id": "..." },
    { "stage": "behavioral", "minutes": 4, "competencies": ["collaboration"] },
    { "stage": "wrap_up", "minutes": 1, "competencies": [] }
  ]
}
```

### 3.4 `POST /v1/interviews/{id}/start`: go live
**Preconditions:** `status ∈ {ready}`, consent recorded, budget available.

**200 Response**
```json
{
  "livekit": { "url": "wss://<project>.livekit.cloud", "token": "eyJ...", "room": "interview-0193..." },
  "interview": { "id": "0193...", "status": "live", "started_at": "..." },
  "features": { "brain_panel": true, "latency_hud": true }
}
```
The API creates the room with metadata `{interview_id, trace_id}`. LiveKit agent dispatch then starts the agent job.

**Errors**

| Status | Code |
|---|---|
| 409 | `INVALID_STATE` |
| 412 | `CONSENT_REQUIRED` |
| 503 | `DEMO_BUDGET_EXHAUSTED` |

### 3.5 `POST /v1/interviews/{id}/messages`: text-mode turn (SSE)
**Request:** `{ "text": "I'd evaluate retrieval with recall@k on a golden set..." }`
**Response:** `text/event-stream`
```
event: turn.accepted
data: {"turn_id":"...","seq":14}

event: token
data: {"delta":"Good — "}

event: token
data: {"delta":"how would you build that golden set?"}

event: turn.completed
data: {"turn_id":"...","seq":15,"action":"follow_up_probe","stage":"technical","interrupted":false}

event: brain.updated
data: { ...BrainPayload... }

event: done
data: {}
```
- `text` is trimmed and must be 1–4000 characters.
- `interrupted` is `true` when the reply was cut off and only part of it was saved.
- **Error events:** `event: error` with a problem+json payload, then the stream closes. If every model fails, the code is `UPSTREAM_ERROR` (502); sending the same text again retries.
- **Errors before streaming** are ordinary responses: `404 NOT_FOUND`, and `409 INVALID_STATE` when the interview isn't live or a reply is still streaming.

### 3.6 `POST /v1/interviews/{id}/code/run` and `/code/submit`
**Request**
```json
{ "language": "python", "code": "def top_k(nums, k): ...", "problem_id": "..." }
```
**200 Response**
```json
{
  "run_id": "...",
  "kind": "run",
  "status": "ok",
  "passed": 2,
  "total": 3,
  "tests": [
    { "name": "example_1", "passed": true, "time_ms": 12, "stdout": "" },
    { "name": "empty_input", "passed": false, "expected": "[]", "actual": "None", "stderr": "" }
  ]
}
```
For `submit`, hidden tests are reported as `{ "name": "hidden_3", "passed": false }`, with no inputs or expected values.

`status` ∈ `ok | compile_error | runtime_error | timeout | runner_unavailable`.

Errors: `409 INVALID_STATE` (not in the coding stage), `429 RATE_LIMITED`, `503 RUNNER_UNAVAILABLE` (the body still returns 200 with `status: runner_unavailable` where possible, EF-07).

### 3.7 `GET /v1/interviews/{id}/events`: lifecycle SSE
Event types:

| Event | Payload | Purpose |
|---|---|---|
| `status.changed` | `{status}` | Interview status updates |
| `plan.ready` | `{plan_version}` | Plan generation finished |
| `report.progress` | `{step: "redacting"\|"scoring"\|"validating"\|"writing"\|"study_plan", pct}` | Report progress (FR-EVAL-04) |
| `report.ready` | `{report_id}` | Report available |
| `report.failed` | `{retrying: bool}` | Report generation failed |

The server sends a heartbeat comment every 15 s.

### 3.8 `GET /v1/interviews/{id}/report`
**200 Response** (practice/demo):
```json
{
  "id": "...",
  "interview_id": "...",
  "verdict": { "type": "readiness", "value": "interview_ready", "confidence": "medium" },
  "overall_score": 3.7,
  "summary": "Strong grasp of RAG evaluation; system-level trade-offs need more depth.",
  "competencies": [
    {
      "competency": { "slug": "rag_systems", "name": "RAG Systems" },
      "status": "scored",
      "score": 4.0,
      "confidence": "high",
      "rationale": "Described chunking and hybrid retrieval with concrete metrics...",
      "rubric_version": 2,
      "evidence": [
        { "id": "...", "turn_id": "...", "offset_ms": 312400, "polarity": "positive",
          "quote": "we measured recall@5 against a 200-question golden set" }
      ]
    }
  ],
  "strengths": [{ "title": "...", "detail": "...", "evidence_ids": ["..."] }],
  "growth_areas": [{ "title": "...", "detail": "...", "evidence_ids": ["..."] }],
  "coding": { "passed": 7, "total": 9, "complexity": "O(n log n)", "hints_used": 1,
              "objective_score": 3.9, "judged_score": 3.5 },
  "study_plan": [{ "topic": "Reranking & latency trade-offs", "why": "...", "priority": 1,
                   "resources": [{ "title": "...", "url": "..." }] }],
  "integrity_notes": [],
  "disclaimer": "AI-generated, advisory assessment. See limitations.",
  "model_info": { "evaluator_model": "...", "prompt_version": "eval@3", "rubric_set": "v2" },
  "created_at": "..."
}
```
For invited interviews viewed by an org member: `verdict.type = "recommendation"` and `value ∈ strong_no|no|lean_no|lean_yes|yes|strong_yes`. The **candidate never receives the recommendation variant**.

Before the report is ready: `202` with `{ "status": "evaluating" }`.

---

## 4. Core schemas (abridged)

```ts
type Interview = {
  id: string; mode: "demo" | "practice" | "invited"; preset: string | null;
  status: "draft"|"planning"|"ready"|"live"|"interrupted"|"completed"|"evaluating"|"evaluated"|"failed"|"abandoned";
  current_stage: Stage | null;
  config: { role_family: RoleFamily; seniority: Seniority; type: InterviewType;
            duration_min: 5|15|30|45; persona: "mentor"|"bar_raiser"|"startup_cto"; language: string; voice_enabled: boolean };
  plan: InterviewPlan | null;
  started_at: string | null; ended_at: string | null; end_reason: string | null;
  created_at: string;
};
type Turn = { id: string; seq: number; speaker: "interviewer"|"candidate"|"system"; stage: Stage;
              text: string; start_offset_ms: number; end_offset_ms: number; interrupted: boolean };
type BrainPayload = {
  stage: Stage; stage_time_left_s: number; total_time_left_s: number;
  coverage: Record<string /*competency slug*/, "none"|"weak"|"sufficient">;
  last_action: TurnAction; why: string; next_probe: string | null;
  difficulty: number; model: string; fallback_used: boolean;
};
type LatencySample = { turn_id: string; eot_ms: number; stt_ms: number; llm_ttft_ms: number; tts_ttfa_ms: number; total_ms: number };
```

---

## 5. Real-time protocol: LiveKit data channel

Room name: `interview-{interview_id}`. Messages are JSON on reliable data packets, with the `topic` set as shown. Every message has `{ "v": 1, "ts": <epoch_ms>, ... }`.

### 5.1 Agent → client
| Topic | Payload | Purpose |
|---|---|---|
| `nk.state` | `{ voice_state: "listening"\|"thinking"\|"speaking"\|"paused", stage, stage_index, stage_count, time_left_s }` | Drives the voice orb and stage bar |
| `nk.caption` | `{ speaker, text, final: bool, turn_id? }` | Live captions (interim + final) |
| `nk.brain` | `BrainPayload` | Brain panel (FR-AGENT-09) |
| `nk.latency` | `LatencySample` | HUD (FR-VOICE-09) |
| `nk.mode` | `{ tts: "on"\|"off", stt: "on"\|"off", reason? }` | Degradation notices (EF-05/06) |
| `nk.stage.coding` | `{ problem_id }` | Opens the coding workspace |
| `nk.stage.system_design` | `{ prompt }` | Opens the whiteboard |
| `nk.ended` | `{ reason }` | Interview over → client navigates to report progress |

### 5.2 Client → agent
| Topic | Payload | Purpose |
|---|---|---|
| `nk.client.pause` | `{ paused: bool }` | "Need a moment" (FR-VOICE-05) |
| `nk.client.text` | `{ text }` | Typed answer while in a voice room (hybrid) |
| `nk.client.mode` | `{ voice_enabled: bool }` | Switch to text mode |
| `nk.client.end` | `{}` | End the interview |

Code snapshots and runs go through REST (§3.6), not the data channel, so they're persisted and authenticated by the API. The API publishes them to the agent via Redis.

---

## 6. Internal event bus: Redis Streams

Stream: `interview:{id}:events`. Producer: the agent (and the API for code events). Consumer group: `persisters` (worker).

| Event type | Payload |
|---|---|
| `turn.created` | `Turn` + `action` + `question_id` |
| `turn.analyzed` | `{turn_id, analysis}` |
| `stage.changed` | `{from, to, at_offset_ms}` |
| `latency.sample` | `LatencySample` |
| `code.snapshot` / `code.run_result` | `{snapshot_id}` / `{run_id, passed, total, status}` |
| `interview.ended` | `{reason}` → triggers the `evaluate` job |

---

## 7. Error code catalog

| HTTP | Code | Meaning |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Body or params failed validation (includes `errors[]`) |
| 400 | `INVALID_PRESET` | Unknown demo preset |
| 401 | `UNAUTHENTICATED` | Missing or invalid token |
| 403 | `FORBIDDEN` | Not the owner or not an org member |
| 403 | `TURNSTILE_FAILED` | Captcha failed |
| 404 | `NOT_FOUND` | Resource missing or not visible |
| 409 | `INVALID_STATE` | Action not allowed in the current interview status/stage |
| 410 | `SHARE_EXPIRED` | Share link expired or revoked |
| 412 | `CONSENT_REQUIRED` | Start called before consent |
| 413 | `FILE_TOO_LARGE` | Upload > 5 MB |
| 415 | `UNSUPPORTED_FILE_TYPE` | Not PDF/DOCX |
| 422 | `JD_UNPARSEABLE` | Couldn't extract competencies |
| 429 | `RATE_LIMITED` | See `retry_after_s` |
| 502 | `UPSTREAM_ERROR` | A provider failed after all fallbacks |
| 503 | `DEMO_BUDGET_EXHAUSTED` | Demo paused for the day |
| 503 | `RUNNER_UNAVAILABLE` | Code runner down |
| 503 | `SERVICE_UNAVAILABLE` | Dependency outage (DB) |

## 8. Webhooks (R3, planned)
`interview.completed` and `report.ready` will be sent to org-configured URLs, signed with `X-Nerkaanal-Signature: t=<ts>,v1=<HMAC-SHA256>`, with retries using exponential backoff for up to 24 h.
