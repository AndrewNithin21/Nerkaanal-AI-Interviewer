<div align="center">

<!-- TODO(Phase 9): replace with logo SVG -->
# nerkaanal · AI

### நேர்காணல் — *Interviews that show their work.*

A real-time **voice AI interviewer** for AI, ML and Data Engineering roles.
It adapts to your answers, runs a live coding round, and backs **every score with evidence** from the interview.

<!-- TODO(Phase 6): live links + badges -->
**[▶ Try the live demo](#)** · **[Watch the 90s video](#)** · **[Read the docs](docs/)**

<!-- Badges (enabled in Phase 0/6):
[![CI](https://github.com/AndrewNithin21/GrayMatter-AI-Interviewer/actions/workflows/ci.yml/badge.svg)](...)
[![Evals](...)](...) [![Coverage](...)](...) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
-->

</div>

> **Status:** 🚧 Specification complete, implementation in progress. See the [Roadmap](ROADMAP.md).

---

## Why Nerkaanal?

*Nerkaanal* (நேர்காணல்) is Tamil for **interview**. Literally, it means *"seeing face to face."*

Most AI interviewers are black boxes: you get a score but never the *why*. Most AI practice tools are text quizzes with generic feedback. Nerkaanal is different:

| | |
|---|---|
| 🎙️ **Real conversation** | Full-duplex voice over WebRTC. Interrupt it, pause to think, ask it to repeat. Target: **< 1.2 s** response latency. |
| 🧠 **Interviews like a senior engineer** | A LangGraph state machine runs the stages, probes vague answers, adapts difficulty, and grounds questions in *your* résumé. |
| 💻 **Live coding with an interviewer who watches** | Monaco editor + sandboxed execution (Python, SQL, more). The AI sees your code and failing tests, and hints when you're stuck. |
| 🔍 **Every verdict has evidence** | A separate evaluator scores against published rubrics. Every score links to the exact quote and moment, which are validated against the transcript. |
| 🪟 **Transparent by design** | Toggle the *Interviewer's Brain* panel to watch its reasoning, and the latency HUD to see each millisecond. |
| 📏 **Measured, not vibes** | An LLM eval suite (agreement, consistency, fairness, injection resistance) runs in CI on every prompt change. |

## Demo

<!-- TODO(Phase 9): GIF of voice interview + report evidence jump -->
_Coming with the R1 release._

## Architecture

```mermaid
flowchart LR
    U[Browser<br/>Next.js] -- REST/SSE --> API[FastAPI]
    U -- WebRTC --> LK[LiveKit]
    LK <--> AG[Voice Agent<br/>VAD · STT · TTS]
    AG -. embeds .-> CORE[[Interview Engine<br/>LangGraph · LLM Gateway · RAG]]
    API -. embeds .-> CORE
    API --> PG[(Postgres + pgvector)]
    API <--> RD[(Redis)]
    AG --> RD
    W[Eval Worker<br/>evidence-linked scoring] --> PG
    RD --> W
    CORE --> LLM[Claude + fallback LLMs]
    API --> J0[Judge0 sandbox]
```

Read more:
- [Architecture](docs/ARCHITECTURE.md)
- [ADRs](docs/adr/)
- [Database schema](docs/DATABASE_SCHEMA.md)
- [API](docs/API_DOCUMENTATION.md)

## Tech stack

**Frontend**
- Next.js
- React
- TypeScript
- Tailwind
- shadcn/ui
- Monaco
- LiveKit client

**Backend**
- FastAPI
- SQLAlchemy
- ARQ
- Postgres + pgvector
- Redis

**AI**
- LangGraph
- LiteLLM (Claude default, provider-agnostic)
- LiveKit Agents
- Deepgram
- Cartesia

**Ops**
- GitHub Actions
- Docker
- Vercel
- LiveKit Cloud
- Neon
- Upstash
- OpenTelemetry
- Langfuse
- Sentry

See [TECH_STACK.md](docs/TECH_STACK.md) for the reasoning behind each choice.

## Quickstart

> Available from Phase 0. Final commands may change.

```bash
git clone https://github.com/AndrewNithin21/GrayMatter-AI-Interviewer.git nerkaanal
cd nerkaanal
cp .env.example .env          # add your API keys (or use MOCK_PROVIDERS=true)
make dev                      # starts postgres, redis, minio, livekit, api, agent, web
make seed                     # competencies, rubrics, question bank, demo presets
open http://localhost:3000
```

## Project documentation

| Doc | What's inside |
|---|---|
| [PRD](docs/PRD.md) | Problem, personas, requirements, metrics |
| [User flows](docs/USER_FLOWS.md) | Journeys and edge cases |
| [Design](docs/DESIGN.md) | Brand, tokens, screens, accessibility |
| [Tech stack](docs/TECH_STACK.md) | Every technology and why |
| [Architecture](docs/ARCHITECTURE.md) | C4 diagrams, latency budget, failure modes |
| [Database schema](docs/DATABASE_SCHEMA.md) | ERD, tables, retention |
| [API](docs/API_DOCUMENTATION.md) | REST, SSE, real-time protocol |
| [Acceptance criteria](docs/ACCEPTANCE_CRITERIA.md) | Definition of Done, testable criteria |
| [Tasks](docs/TASKS.md) | Phase-by-phase development plan |

## Responsible AI

Nerkaanal's assessments are **advisory**.
- It does not analyze faces, emotions, accents or demographics.
- The evaluator never sees the candidate's name.
- Fairness is measured and published.

More detail in the PRD (§8.4); the Model Card is coming in R2.

## Roadmap

See [ROADMAP.md](ROADMAP.md).

## License

MIT © Andrew Nithin
