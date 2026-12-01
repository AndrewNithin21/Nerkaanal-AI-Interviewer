# Security Policy

## Reporting a vulnerability

Please report vulnerabilities **privately** through GitHub's [private vulnerability reporting](https://github.com/AndrewNithin21/Nerkaanal-AI-Interviewer/security/advisories/new). Do not open public issues for security problems.

Please include:
- A description of the issue and its impact.
- Steps to reproduce, or a proof of concept.
- Affected endpoints, components or versions.

You can expect an acknowledgement within 72 hours, and a status update within 7 days.

## Scope

In scope:
- The web app
- The API
- The voice agent
- Authentication and authorization
- File uploads
- Code-execution sandboxing
- Prompt-injection paths that affect scoring or expose data

Out of scope:
- Denial of service against the free-tier demo
- Findings in third-party services (LiveKit, Clerk, Judge0, etc.); report those to the vendor
- Missing best-practice headers without a demonstrated impact

## Supported versions

Only the latest release on `main` receives fixes.

## Design notes

Security architecture is documented in [docs/ARCHITECTURE.md §10](docs/ARCHITECTURE.md). The key points:
- Candidate code never runs on our servers; it runs in Judge0.
- Hidden tests never reach the client.
- PII is redacted before LLM traces and logs.
- Every resource access is checked for ownership.
