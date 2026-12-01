# Nerkaanal AI — Tech Stack

| Field | Value |
|---|---|
| Status | Draft v0.1 — awaiting review |
| Last updated | 2026-12-01 |
| Related | [ARCHITECTURE](ARCHITECTURE.md) · [ADRs](adr/) |

> **Versions:** the exact versions are pinned in lockfiles (`pnpm-lock.yaml`, `uv.lock`) when the project is scaffolded in Phase 0, using the latest stable releases. The table lists the minimum major versions we design for.
> **Free tiers:** the free-tier limits are re-verified during Phase 6 (deploy). See the cost table in §9.

---

## 1. Frontend — `apps/web`

| Technology | Version | Purpose | Why (vs. alternatives) |
|---|---|---|---|
| **Next.js** (App Router) | 16 | Web framework, SSR/ISR landing page, route handlers | Industry standard and Vercel-native. RSC keeps the landing page fast. (vs. Vite SPA: worse SEO and first paint) |
| **React** | ≥ 19 | UI | Ecosystem, concurrent features |
| **TypeScript** (strict) | ≥ 5.6 | Type safety | — |
| **Tailwind CSS** | ≥ 4 | Styling with design tokens | Fast, consistent, pairs with shadcn |
| **shadcn/ui** + Radix | latest | Accessible component primitives | We own the code; accessible by default (vs. MUI: heavy, harder to brand) |
| **Framer Motion** | latest | Voice-orb and panel animation | Springs, reduced-motion support |
| **TanStack Query** | ≥ 5 | Server state, caching, retries | De-facto standard |
| **Zustand** | ≥ 5 | Interview-room client state | Minimal; avoids Redux boilerplate |
| **LiveKit Client SDK** + `@livekit/components-react` | latest | WebRTC audio, data channel | Matches the voice backend |
| **Monaco Editor** (`@monaco-editor/react`) | latest | Code editor | The VS Code engine; familiar to candidates |
| **Excalidraw** | latest | System design whiteboard (R2) | Open source, exports scene JSON + PNG |
| **Recharts** | latest | Radar and trend charts | Simple, themeable |
| **Clerk** (`@clerk/nextjs`) | latest | Auth UI and sessions | Free tier, OAuth and magic link, orgs for recruiters (vs. Auth.js: more DIY; Supabase Auth: couples us to Supabase) |
| **openapi-typescript** + `openapi-fetch` | latest | Typed API client generated from FastAPI's OpenAPI | A single source of truth for contracts |
| **Zod** | ≥ 3 | Form validation | Pairs with react-hook-form |
| **react-hook-form** | latest | Setup wizard forms | — |
| **Sonner** | latest | Toasts | — |

## 2. Backend API — `apps/api`

| Technology | Version | Purpose | Why |
|---|---|---|---|
| **Python** | 3.12 | Runtime | The AI ecosystem; LiveKit Agents and LangGraph are Python-first |
| **FastAPI** | latest | REST + SSE API | Async, automatic OpenAPI docs, Pydantic integration (vs. Django: heavier; Flask: no async or typing) |
| **Pydantic** | ≥ 2 | Schemas, settings (`pydantic-settings`) | Validation and structured LLM outputs |
| **SQLAlchemy** | ≥ 2 (async) | ORM | Mature, typed 2.0 API (vs. SQLModel: fewer advanced features) |
| **Alembic** | latest | DB migrations | Standard with SQLAlchemy |
| **asyncpg** | latest | Postgres driver | Fastest async driver |
| **pgvector** (Python) | latest | Vector column types | — |
| **ARQ** | latest | Async background job queue on Redis | Lightweight and asyncio-native (vs. Celery: heavy, sync-first) |
| **redis-py** (async) | ≥ 5 | Cache, pub/sub, rate limiting | — |
| **sse-starlette** | latest | Server-Sent Events | Streams text-mode responses and report progress |
| **structlog** | latest | Structured JSON logs | Correlation IDs |
| **PyJWT** / Clerk JWKS | latest | JWT verification | — |
| **pypdf** + **python-docx** | latest | Résumé parsing | Lightweight. The LLM structures the extracted text |
| **httpx** | latest | Outbound HTTP (Judge0, etc.) | Async |
| **tenacity** | latest | Retries with backoff | — |
| **WeasyPrint** (R2) | latest | Report PDF export | HTML → PDF that reuses the report templates |

## 3. Voice agent — `apps/agent`

| Technology | Purpose | Why |
|---|---|---|
| **LiveKit Agents** (Python) ≥ 1.x | Real-time voice pipeline: VAD, STT, LLM, TTS, interruptions, turn detection | Production-grade WebRTC, plugin ecosystem, LiveKit Cloud can host the agent (vs. Pipecat: also good, but no free hosted agent platform; OpenAI Realtime: locks us to one provider and costs more) |
| **Silero VAD** | Voice activity detection | Fast, local, free |
| **LiveKit turn-detector model** | Semantic end-of-turn detection | Doesn't cut off candidates who pause to think (FR-VOICE-04) |
| **Deepgram** (Nova family, streaming) | Speech-to-text | Low latency, accurate, signup credit. Adapter allows swapping to AssemblyAI/Whisper |
| **Cartesia** (Sonic) — primary; **ElevenLabs** — alternate | Text-to-speech | Lowest time-to-first-audio, natural voices; personas map to voices |
| **Browser `speechSynthesis`** | Last-resort TTS fallback in the client | Zero cost (EF-05) |

## 4. AI core — `packages/core`

| Technology | Purpose | Why |
|---|---|---|
| **LangGraph** | Interview state machine (stages, probing, timekeeping) | Explicit, testable, checkpointable graphs. The Brain panel visualizes them (vs. free-form agent loops: unpredictable) |
| **LiteLLM** (SDK, not the proxy) | Provider-agnostic LLM calls, fallbacks, cost calculation | One interface for Claude, OpenAI, Gemini, Groq and others |
| **Anthropic Claude** (default) | Interviewer + evaluator models | Strong reasoning and instruction following, long context. The fast tier handles conversational turns; the strongest tier handles evaluation |
| **Fallback provider** (OpenAI or Gemini) | Failover (NFR-REL-01) | Resilience |
| **Embeddings** (Voyage AI or OpenAI `text-embedding-3-small`) | Question bank, JD and résumé retrieval | Cheap and good quality. Behind an interface |
| **Jinja2** + YAML front-matter | Versioned prompt templates | Prompts are code: diffable, testable, versioned (NFR-MAINT-03) |
| **Instructor**-style structured outputs (Pydantic) | Evaluator scores and evidence | Schema-validated JSON with retries |

**Model routing:**

| Task | Model tier | Reason |
|---|---|---|
| Live conversational turn | Fast tier (e.g. Claude Haiku class) | Latency budget ≤ 500 ms TTFT |
| Interview planning (pre-interview) | Mid tier (Sonnet class) | Quality; not latency-critical |
| Evaluation and report | Top tier (Opus/Sonnet class) | Highest judgment quality, async |
| Demo mode | Fast/mid tiers only | Cost cap |

Exact model IDs live in config (`LLM_MODEL_*` env vars), never in code.

## 5. Data

| Technology | Purpose | Why |
|---|---|---|
| **PostgreSQL 16** (Neon in prod) | Primary datastore | Relational integrity; Neon has a generous free tier and branching for preview environments |
| **pgvector** + HNSW index | Vector search | One datastore instead of a separate vector DB (ADR-0005) |
| **Redis** (Upstash in prod) | Job queue, pub/sub between API and agent, rate limits, interview hot state | Serverless free tier |
| **Cloudflare R2** (S3 API) | Audio recordings, résumés, diagram images, PDFs | Zero egress fees, free tier, S3-compatible (SeaweedFS locally; MinIO no longer publishes images) |

## 6. Code execution

| Technology | Purpose | Why |
|---|---|---|
| **Judge0 CE** (RapidAPI hosted in prod; self-hosted Docker optional) | Sandboxed multi-language execution, including SQL (SQLite) | Untrusted code never runs on our servers (ADR-0007). Adapter allows swapping to Piston or a self-hosted instance |

## 7. Observability and quality

| Technology | Purpose |
|---|---|
| **OpenTelemetry** (Python + JS SDKs) | Traces and metrics across web → API → agent |
| **Grafana Cloud** (free) | OTel backend: traces (Tempo), metrics (Prometheus), logs (Loki), dashboards |
| **Langfuse** (cloud free tier) | LLM tracing, prompt versions, eval scores, cost |
| **Sentry** (free) | Error tracking, frontend and backend |
| **PostHog** (free, optional) | Product analytics (demo funnel, completion rate) |

## 8. Testing, tooling and DevOps

| Area | Tools |
|---|---|
| Python quality | **uv** (packages/workspaces), **Ruff** (lint + format), **mypy --strict**, **pytest**, pytest-asyncio, **testcontainers** (Postgres/Redis), coverage.py |
| JS quality | **pnpm** workspaces, ESLint (flat config), Prettier, `tsc --noEmit`, **Vitest** + Testing Library, **Playwright** + `@axe-core/playwright` |
| LLM evals | Custom harness in `evals/` (pytest-based) + Langfuse datasets; LLM-as-judge with fixed rubrics |
| Load testing | **k6** (API), plus a LiveKit load-test CLI for voice rooms |
| Git hygiene | pre-commit, Conventional Commits (enforced by the `conventional-pre-commit` hook, so no Node dependency), gitleaks. No release automation: milestones are tagged by hand. |
| CI/CD | **GitHub Actions**: lint/type/test, evals, e2e, CodeQL, Dependabot, deploy |
| Containers | Docker (multi-stage, non-root, distroless/slim), docker-compose for local dev |
| Task runner | `Makefile` (cross-platform targets; also usable through Git Bash on Windows) |
| Docs | **MkDocs Material** → GitHub Pages; Mermaid diagrams |
| IaC (optional, R3) | Terraform for the Cloudflare, Neon and Upstash resources |

## 9. Hosting and cost (target ≤ $10/month)

| Component | Provider | Plan | Expected cost |
|---|---|---|---|
| Web | Vercel | Hobby | $0 |
| API + ARQ worker | Render (free web service) **or** Koyeb free; fallback Fly.io | Free / ~$3 | $0–3 |
| Voice agent | LiveKit Cloud | Build (free) + agent hosting | $0 within free minutes |
| Postgres | Neon | Free | $0 |
| Redis | Upstash | Free | $0 |
| Object storage | Cloudflare R2 | Free tier | $0 |
| Auth | Clerk | Free | $0 |
| STT | Deepgram | Signup credit, then pay-as-you-go | ~$0–2 |
| TTS | Cartesia / ElevenLabs | Free tier | $0–5 |
| LLM | Anthropic (+ fallback) | Pay-as-you-go | ~$3–5 (demo capped by budget guard) |
| Code execution | Judge0 via RapidAPI | Free tier | $0 |
| Observability | Langfuse, Sentry, Grafana Cloud | Free tiers | $0 |
| Domain (optional) | e.g. `nerkaanal.dev` | — | ~$1/month amortized |

**Known constraint:** free web services on Render and Koyeb may sleep when idle, which means cold starts. Mitigations:
- The landing page is static (Vercel), so it's unaffected.
- A "warming up" state is shown while the API wakes.
- A scheduled ping runs during demo hours (GitHub Actions cron).
- The documented upgrade path is Fly.io or Render's paid tier.

## 10. Local development
- `make infra-up` (docker compose, `infra/docker-compose.yml`) starts:
  - Postgres + pgvector
  - Redis
  - SeaweedFS S3 (R2 stand-in)
  - `livekit-server --dev`
  - Judge0 is added in Phase 5 if self-hosted execution is needed
- The API, worker, agent and web app run **on the host** for fast hot reload. `make dev` starts the infrastructure, then the API and web app. Production Dockerfiles arrive in Phase 6 (T6.2).
- Requirements:
  - Docker Desktop
  - Node ≥ 22 with pnpm
  - uv (installs Python 3.12)
  - GNU make (on Windows: `winget install ezwinports.make`, run from Git Bash)
  - API keys for the LLM, Deepgram and TTS. **Mock adapters** let you run everything offline with fake STT, LLM and TTS for tests and UI work.
