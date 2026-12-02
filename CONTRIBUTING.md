# Contributing to Nerkaanal AI

Thanks for your interest! Nerkaanal is a portfolio project, but issues and pull requests are welcome.

## Setup

**Requirements:**
- [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 for you)
- Node ≥ 22 with [pnpm](https://pnpm.io)
- Docker (also needed by the tests: they start Postgres and Redis containers)
- GNU make

On Windows, run `make` from Git Bash.

```bash
make install     # Python + JS deps and git hooks
cp .env.example .env
make dev         # local infrastructure + migrations + API (:8000) + web (:3000)
make check       # lint, typecheck and tests: run before every PR
make gen-client  # after changing the API: refresh openapi.json and the typed web client
```

## How we work

- **Specs first.** Read the relevant docs in [`docs/`](docs/) before changing behavior. If your change alters behavior, update the spec in the same PR.
- **Traceability.** Each requirement has an ID (e.g. `FR-VOICE-03`) and acceptance criteria (e.g. `AC-FR-VOICE-03.1`) in [`docs/ACCEPTANCE_CRITERIA.md`](docs/ACCEPTANCE_CRITERIA.md). Reference them in your PR.
- **Tests first.** New logic gets a failing test first, then the code to pass it. Test through public interfaces (HTTP endpoints, module APIs), not internals.
- **Small PRs.** One task per PR where possible.

## Commit messages

[Conventional Commits](https://www.conventionalcommits.org/) are enforced by a commit-msg hook:

```
feat(core): add follow-up probe selection
fix(api): return 409 when starting a finished interview
docs: clarify retention policy
```

PR titles become the squash-merge commit message, so they follow the same format.

## Code style

| Area | Rules |
|---|---|
| Python | Ruff (lint + format), mypy `--strict`, Pydantic v2 |
| TypeScript | strict mode, ESLint, Prettier |
| Prompts | Only in `packages/core/prompts/`, versioned. A prompt change requires the eval suite to pass. |

## Reporting security issues

Please **don't** open a public issue. Use [private vulnerability reporting](https://github.com/AndrewNithin21/Nerkaanal-AI-Interviewer/security/advisories/new). See [SECURITY.md](SECURITY.md).

## Code of conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md).
