# Nerkaanal AI — Database Schema

| Field | Value |
|---|---|
| Status | Draft v0.1 — awaiting review |
| Last updated | 2026-12-01 |
| Engine | PostgreSQL 16 + `pgvector`, `pg_trgm`, `citext` extensions |
| Migrations | Alembic (`apps/api/migrations`). This document is updated in the same PR as any migration |
| Related | [ARCHITECTURE](ARCHITECTURE.md) · [API_DOCUMENTATION](API_DOCUMENTATION.md) |

---

## 1. Conventions
- **Primary keys:** `id UUID` (UUIDv7, time-ordered, generated in the app).
- **Timestamps:** `created_at` / `updated_at` as `TIMESTAMPTZ NOT NULL DEFAULT now()`, with an `updated_at` trigger.
- **Soft delete:** `deleted_at TIMESTAMPTZ NULL` on user-owned roots (`users`, `interviews`). Hard purges are done by the retention jobs.
- **Enums:** Postgres `ENUM` types, mirrored by Python `StrEnum` in `nerkaanal_core.domain`.
- **JSONB:** used for versioned, schema-validated documents (plans, matrices, analyzer output). Every JSONB column has a Pydantic model and a `schema_version` key.
- **Media offsets:** `*_offset_ms` are milliseconds from `interviews.started_at`, which gives replay sync.
- **Naming:** snake_case, plural table names, FK columns `<entity>_id`, indexes `ix_<table>_<cols>`.
- **Money:** `NUMERIC(12,6)` USD.
- **Embeddings:** `VECTOR(1024)`. The dimension is set by `EMBEDDING_DIM`; changing it requires a migration and re-embedding.

## 2. Entity-relationship diagram

```mermaid
erDiagram
    users ||--o{ org_memberships : has
    organizations ||--o{ org_memberships : has
    organizations ||--o{ job_profiles : owns
    users ||--o{ job_profiles : creates
    job_profiles ||--o{ candidates : invites
    users ||--o{ resumes : uploads
    users ||--o{ interviews : takes
    guest_sessions ||--o{ interviews : "demo"
    candidates ||--o| interviews : "invited to"
    job_profiles ||--o{ interviews : "based on"
    resumes ||--o{ interviews : personalizes
    interviews ||--o{ turns : contains
    interviews ||--o{ code_snapshots : has
    interviews ||--o{ code_runs : has
    interviews ||--o{ diagram_snapshots : has
    interviews ||--o{ evaluations : "scored by"
    interviews ||--o| reports : produces
    interviews ||--o{ integrity_events : logs
    interviews ||--o{ llm_calls : meters
    interviews ||--o{ latency_samples : measures
    interviews ||--o{ human_reviews : "reviewed in"
    coding_problems ||--o{ code_runs : "tested by"
    competencies ||--o{ rubrics : "versioned by"
    competencies ||--o{ questions : categorizes
    competencies ||--o{ evaluations : "scored on"
    evaluations ||--o{ evidence : cites
    turns ||--o{ evidence : "quoted in"
    code_runs ||--o{ evidence : "cited in"
    reports ||--o{ report_shares : "shared via"
```

## 3. Enum types

| Enum | Values |
|---|---|
| `user_role` | `candidate`, `recruiter`, `admin` |
| `org_role` | `owner`, `recruiter`, `viewer` |
| `role_family` | `ai_engineer`, `data_engineer`, `ml_engineer`, `software_engineer`, `other` |
| `seniority` | `intern`, `junior`, `mid`, `senior`, `staff` |
| `interview_type` | `technical`, `behavioral`, `mixed`, `system_design` |
| `interview_mode` | `demo`, `practice`, `invited` |
| `interview_status` | `draft`, `planning`, `ready`, `live`, `interrupted`, `completed`, `evaluating`, `evaluated`, `failed`, `abandoned` |
| `stage` | `intro`, `resume_deep_dive`, `technical`, `coding`, `system_design`, `behavioral`, `candidate_questions`, `wrap_up` |
| `speaker` | `interviewer`, `candidate`, `system` |
| `turn_action` | `ask_new_question`, `follow_up_probe`, `clarify`, `hint`, `acknowledge_and_transition`, `redirect`, `close`, `answer` |
| `code_run_kind` | `run`, `submit` |
| `evaluation_status` | `scored`, `insufficient_evidence`, `failed` |
| `confidence` | `low`, `medium`, `high` |
| `verdict_type` | `readiness`, `recommendation` |
| `candidate_status` | `invited`, `started`, `completed`, `expired`, `withdrawn` |
| `integrity_event_type` | `tab_hidden`, `window_blur`, `large_paste`, `long_silence`, `multiple_voices` (R3) |
| `llm_task` | `turn`, `analyze`, `plan`, `parse_resume`, `extract_matrix`, `evaluate`, `report`, `vision`, `guardrail`, `embed` |

## 4. Tables

### 4.1 Identity and organizations

**`users`**

| Column | Type | Constraints / notes |
|---|---|---|
| id | UUID | PK |
| clerk_user_id | TEXT | UNIQUE, NOT NULL |
| email | CITEXT | UNIQUE, NOT NULL (PII) |
| display_name | TEXT | NULL (PII) |
| role | user_role | NOT NULL DEFAULT `candidate` |
| target_role_family | role_family | NULL; drives dashboard suggestions |
| created_at, updated_at, deleted_at | TIMESTAMPTZ | |

**`organizations`**: `id`, `clerk_org_id TEXT UNIQUE`, `name TEXT NOT NULL`, `created_at`, `updated_at`.

**`org_memberships`**: `org_id FK→organizations ON DELETE CASCADE`, `user_id FK→users ON DELETE CASCADE`, `role org_role NOT NULL`, `created_at`. **PK (org_id, user_id)**.

**`guest_sessions`**

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK; carried in the signed guest token |
| ip_hash | TEXT | SHA-256(IP + daily salt), for rate-limit audit only |
| created_at | TIMESTAMPTZ | |
| expires_at | TIMESTAMPTZ | created + 24 h; purge target |
| claimed_by_user_id | UUID | FK→users NULL; set when a guest signs up (UF-05) |

### 4.2 Roles, candidates, résumés

**`job_profiles`**

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| owner_user_id | UUID | FK→users NOT NULL |
| org_id | UUID | FK→organizations NULL (NULL = personal practice profile) |
| title | TEXT | NOT NULL |
| role_family | role_family | NOT NULL |
| seniority | seniority | NOT NULL |
| jd_text | TEXT | NULL |
| competency_matrix | JSONB | NOT NULL; `[{competency_id, weight, target_level}]`, weights sum to 1 |
| default_config | JSONB | NOT NULL; type, duration, persona, problem pool, stages |
| is_preset | BOOLEAN | DEFAULT false; true for the 3 demo presets |
| created_at, updated_at | TIMESTAMPTZ | |

Index: `ix_job_profiles_org_id`.

**`candidates`** (recruiter invites, R2)

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| org_id | UUID | FK NOT NULL |
| job_profile_id | UUID | FK NOT NULL |
| user_id | UUID | FK→users NULL (linked when the candidate signs in) |
| display_name | TEXT | PII |
| email | CITEXT | NULL, PII |
| invite_token_hash | TEXT | UNIQUE; SHA-256 of the invite token |
| invite_expires_at | TIMESTAMPTZ | |
| status | candidate_status | NOT NULL DEFAULT `invited` |
| created_at, updated_at | | |

Index: `ix_candidates_job_profile_id_status`.

**`resumes`**

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| owner_user_id | UUID | FK→users NULL; guest résumés use guest_session_id |
| guest_session_id | UUID | FK NULL |
| storage_key | TEXT | R2 key (private) |
| file_name, mime_type | TEXT | |
| size_bytes | INT | CHECK ≤ 5 MB |
| parsed | JSONB | `{skills[], experiences[], projects[], education[]}` |
| highlights | JSONB | `[{id, claim, context, probe_ideas[]}]`, used for résumé-grounded questions |
| parse_status | TEXT | `pending/parsed/failed` |
| created_at | | |

CHECK: exactly one of `owner_user_id` / `guest_session_id` is set.

### 4.3 Interviews and the live session

**`interviews`**: the aggregate root.

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| owner_user_id | UUID | FK→users NULL |
| guest_session_id | UUID | FK NULL |
| candidate_id | UUID | FK→candidates NULL (invited mode) |
| job_profile_id | UUID | FK NULL |
| resume_id | UUID | FK NULL |
| mode | interview_mode | NOT NULL |
| preset | TEXT | NULL; `ai_engineer` / `data_engineer` / `ml_engineer` for demo |
| config | JSONB | NOT NULL; `{type, role_family, seniority, duration_min, persona, language, voice_enabled}` |
| plan | JSONB | NULL until planned; `{role_title, plan_version, stages:[{stage, minutes, competencies[], seed_questions:[{id, competency, text, difficulty}]}]}`. The public API leaves out the seed questions. |
| status | interview_status | NOT NULL DEFAULT `draft` |
| current_stage | stage | NULL |
| state_snapshot | JSONB | Latest `InterviewState` checkpoint (durable copy) |
| consent | JSONB | NOT NULL once live; `{recording: bool, evaluation: true, accepted_at, policy_version}` |
| livekit_room | TEXT | UNIQUE NULL |
| recording_key | TEXT | R2 key NULL |
| trace_id | TEXT | OTel trace id |
| started_at, ended_at | TIMESTAMPTZ | NULL |
| end_reason | TEXT | `completed/time_up/user_ended/budget/disconnected/error` |
| cost_usd | NUMERIC(12,6) | Running total, rolled up from llm_calls + speech usage |
| created_at, updated_at, deleted_at | | |

Not created yet: `candidate_id`, `job_profile_id` and `resume_id` (and `turns.question_id`'s foreign key) arrive with the tables they point to.

Indexes: `ix_interviews_owner_user_id_created_at DESC`, `ix_interviews_status` (partial, `WHERE status IN ('live','evaluating')`), `ix_interviews_candidate_id`.
CHECK: exactly one of `owner_user_id` / `guest_session_id` is set.

**`turns`**: one utterance per row.

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| interview_id | UUID | FK ON DELETE CASCADE |
| seq | INT | Monotonic per interview |
| speaker | speaker | NOT NULL |
| stage | stage | NOT NULL |
| action | turn_action | NULL (interviewer turns) |
| text | TEXT | NOT NULL (PII possible) |
| start_offset_ms, end_offset_ms | INT | Replay sync |
| interrupted | BOOLEAN | DEFAULT false (barge-in) |
| question_id | UUID | FK→questions NULL |
| competency_tags | TEXT[] | Set by the turn analyzer |
| analysis | JSONB | Turn-analyzer output: `{signals[], coverage_delta, probe_suggestion, difficulty_delta}` |
| created_at | | |

UNIQUE `(interview_id, seq)`. Indexes: `ix_turns_interview_id_seq`, GIN on `competency_tags`, trigram index on `text` for transcript search (R2).

**`latency_samples`**: `id`, `interview_id FK NULL`, `turn_id FK NULL` (both ON DELETE SET NULL, like `llm_calls`, because they are kept longer than interviews), `eot_ms`, `stt_ms`, `llm_ttft_ms`, `tts_ttfa_ms`, `total_ms`, `model TEXT`, `fallback_used BOOL`, `created_at`. Index `(interview_id)`.

**`integrity_events`** (R2): `id`, `interview_id FK`, `type integrity_event_type`, `offset_ms INT`, `payload JSONB`, `created_at`.

### 4.4 Coding and system design

**`coding_problems`**

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| slug | TEXT | UNIQUE |
| title | TEXT | |
| statement_md | TEXT | |
| difficulty | SMALLINT | 1–5 |
| role_tags | role_family[] | e.g. `{data_engineer}` for SQL problems |
| languages | TEXT[] | Allowed languages (`python`, `sql`, `javascript`, `java`, `go`) |
| starter_code | JSONB | `{lang: code}` |
| sample_tests | JSONB | Visible to the candidate |
| hidden_tests | JSONB | **Never** returned by the public API |
| sql_schema | TEXT | NULL; DDL + seed data for SQL problems |
| reference_complexity | TEXT | e.g. `O(n log n)` |
| hint_ladder | JSONB | `[level1, level2, level3]` |
| is_active | BOOLEAN | |

**`code_snapshots`**: `id`, `interview_id FK`, `problem_id FK`, `language`, `code TEXT`, `offset_ms`, `created_at`. Index `(interview_id, offset_ms)`. Snapshots are deduplicated by content hash (`code_sha256 TEXT`).

**`code_runs`**

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| interview_id | UUID | FK |
| problem_id | UUID | FK |
| kind | code_run_kind | |
| language | TEXT | |
| code_snapshot_id | UUID | FK |
| results | JSONB | Per test: `{name, passed, stdout_trunc, stderr_trunc, time_ms, memory_kb}`; hidden test inputs omitted |
| passed, total | SMALLINT | |
| status | TEXT | `ok/compile_error/runtime_error/timeout/runner_unavailable` |
| offset_ms | INT | |
| created_at | | |

**`diagram_snapshots`** (R2): `id`, `interview_id FK`, `scene JSONB` (Excalidraw), `image_key TEXT`, `offset_ms`, `vision_summary JSONB`, `created_at`.

### 4.5 Knowledge: competencies, rubrics, questions

**`competencies`**: `id`, `slug UNIQUE` (e.g. `rag_systems`, `data_modeling`, `ml_fundamentals`, `communication`), `name`, `description`, `category TEXT` (technical/behavioral/coding/design), `role_tags role_family[]`.

**`rubrics`**: `id`, `competency_id FK`, `version INT`, `anchors JSONB` (`{"1": "...", ..., "5": "..."}` behavioral anchors), `is_current BOOL`, `created_at`. UNIQUE `(competency_id, version)`; a partial unique index on `(competency_id) WHERE is_current`.

**`questions`**

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| competency_id | UUID | FK |
| role_tags | role_family[] | |
| level | seniority | Target level |
| type | interview_type | |
| difficulty | REAL | 0–1, aligned with adaptive difficulty |
| text | TEXT | |
| follow_ups | JSONB | Suggested probes |
| good_answer_signals | JSONB | Hints for the turn analyzer, **not** shown to candidates |
| source | TEXT | `curated` / `generated` |
| embedding | VECTOR(1024) | |
| is_active | BOOLEAN | |

Indexes: HNSW on `embedding vector_cosine_ops` (`m=16, ef_construction=64`); btree `(competency_id, level)`; GIN on `role_tags`.

### 4.6 Evaluation and reports

**`evaluations`**: one row per (interview, competency).

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| interview_id | UUID | FK ON DELETE CASCADE |
| competency_id | UUID | FK |
| rubric_id | UUID | FK (exact version used) |
| status | evaluation_status | |
| score | NUMERIC(2,1) | 1.0–5.0, NULL if insufficient evidence |
| confidence | confidence | |
| rationale | TEXT | |
| model, prompt_version | TEXT | Reproducibility |
| run_id | UUID | Groups the rows from a single evaluation run (re-runs keep history) |
| created_at | | |

UNIQUE `(interview_id, competency_id, run_id)`.

**`evidence`**: `id`, `evaluation_id FK ON DELETE CASCADE`, `turn_id FK NULL`, `code_run_id FK NULL`, `diagram_snapshot_id FK NULL`, `quote TEXT NOT NULL`, `offset_ms INT`, `polarity TEXT` (`positive/negative/neutral`), `validated BOOL NOT NULL`. CHECK: at least one source FK is set.

**`reports`**

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| interview_id | UUID | FK UNIQUE per current run |
| run_id | UUID | Matches `evaluations.run_id` |
| verdict_type | verdict_type | `readiness` for demo/practice; `recommendation` for invited |
| verdict | TEXT | Readiness: `not_yet_ready/developing/interview_ready/strong`. Recommendation: `strong_no` … `strong_yes` |
| confidence | confidence | |
| overall_score | NUMERIC(3,2) | Weighted |
| summary | TEXT | |
| strengths, growth_areas | JSONB | `[{title, detail, evidence_ids[]}]` |
| study_plan | JSONB | `[{topic, why, resources[{title,url}], priority}]` |
| coding_summary | JSONB | `{passed, total, complexity, hints_used, objective_score, judged_score}` |
| pdf_key | TEXT | NULL |
| created_at | | |

**`report_shares`** (R2): `id`, `report_id FK`, `token_hash UNIQUE`, `created_by FK→users`, `expires_at`, `revoked_at NULL`, `view_count INT`.

**`human_reviews`** (R2): `id`, `interview_id FK`, `reviewer_user_id FK`, `decision TEXT` (`advance/reject/hold`), `notes TEXT`, `created_at`. These are stored separately from AI verdicts (FR-REC-05).

### 4.7 Metering and audit

**`llm_calls`**

| Column | Type | Notes |
|---|---|---|
| id | UUID | PK |
| interview_id | UUID | FK NULL, ON DELETE SET NULL (some calls, such as embeddings, aren't tied to an interview; cost history outlives interviews) |
| task | llm_task | |
| provider, model | TEXT | |
| prompt_name, prompt_version | TEXT | |
| input_tokens, output_tokens, cached_tokens | INT | |
| cost_usd | NUMERIC(12,6) | |
| latency_ms, ttft_ms | INT | |
| status | TEXT | `ok/error/fallback` |
| error_code | TEXT | NULL |
| langfuse_trace_id | TEXT | |
| created_at | | |

Indexes: `(interview_id)`, BRIN on `created_at` (large append-only table), `(created_at, task)` for cost dashboards.

**`speech_usage`**: `id`, `interview_id FK`, `provider`, `kind` (`stt`/`tts`), `seconds NUMERIC`, `characters INT`, `cost_usd`, `created_at`.

**`audit_log`**: `id`, `actor_user_id NULL`, `actor_type` (`user/system/admin`), `action TEXT` (e.g. `report.shared`, `account.deleted`), `entity_type`, `entity_id`, `metadata JSONB`, `created_at`. It is append-only, and the app's DB role has no UPDATE or DELETE grant on it.

**`byok_credentials`** (R2): `id`, `user_id FK UNIQUE per provider`, `provider TEXT`, `ciphertext BYTEA` (AES-GCM, key from `BYOK_ENCRYPTION_KEY`), `last4 TEXT`, `created_at`.

## 5. PII, retention and deletion

| Data | PII? | Retention (default) | Purge mechanism |
|---|---|---|---|
| Guest interviews + all children | Yes | 24 h unless claimed | Nightly `purge_guests` job |
| Audio recordings (R2) | Yes (voice) | 30 days | Nightly `purge_audio`; sets `recording_key = NULL` |
| Turns, code, evaluations, reports | Yes | 180 days | Nightly `purge_interviews` (hard delete cascade) |
| Résumés (R2 + parsed) | Yes | Until the user deletes them, or 180 days unused | `purge_resumes` |
| llm_calls / latency / speech_usage | No (IDs only) | 400 days | Aggregated monthly, then purged |
| audit_log | Minimal | 400 days | — |

- **Account deletion (FR-ACC-05):** soft-deletes the user immediately, then an async job hard-deletes all owned rows and R2 objects, requests Langfuse trace deletion, and writes an `audit_log` entry.
- **LLM traces:** PII-redacted before they're sent (NFR-RAI-05). The evaluator receives identity-redacted text.

## 6. Redis keyspace (non-durable state)

| Key | Type | TTL | Purpose |
|---|---|---|---|
| `interview:{id}:state` | STRING (JSON) | 24 h | Hot `InterviewState` checkpoint |
| `interview:{id}:events` | STREAM | 48 h | Agent → worker events (turns, stage, brain, latency) |
| `interview:{id}:brain` | STRING | 2 h | Latest Brain panel payload |
| `cost:day:{date}` | FLOAT | 48 h | Demo budget guard |
| `cost:interview:{id}` | FLOAT | 24 h | Per-interview cap |
| `rl:{scope}:{key}` | ZSET | window | Sliding-window rate limits |
| `arq:*` | — | — | Job queue internals |

## 7. Migration and seeding strategy
- Alembic autogenerate plus manual review. **Migrations must be backward-compatible with the previous app version** (expand → migrate → contract), because deploys aren't atomic across services.
- CI runs `alembic upgrade head` → `downgrade -1` → `upgrade head` against a testcontainer.
- **Seeds** (`make seed`):
  - competencies + rubrics (YAML in `data/rubrics/`)
  - questions (YAML in `data/question_bank/`, embedded at seed time)
  - coding problems (`data/problems/`)
  - the 3 demo `job_profiles` presets

  Seeding is idempotent: upsert by slug.
- **Preview environments:** each PR gets a Neon branch, then migrate and seed.
