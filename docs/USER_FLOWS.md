# Nerkaanal AI — User Flows

| Field | Value |
|---|---|
| Status | Draft v0.1 — awaiting review |
| Last updated | 2026-12-01 |
| Related | [PRD](PRD.md) · [DESIGN](DESIGN.md) · [ACCEPTANCE_CRITERIA](ACCEPTANCE_CRITERIA.md) |

Each flow lists the PRD requirement IDs it covers. The diagrams are Mermaid and render natively on GitHub.

---

## UF-01 — Guest demo (portfolio visitor)
**Persona:** P4 Visitor · **Covers:** FR-ACC-01, FR-SETUP-06/07, FR-VOICE-*, FR-EVAL-01..04 · **Goal:** first interaction within 30 s

```mermaid
flowchart TD
    A[Landing page] -->|Click 'Try a 5-min interview'| B{Demo budget<br/>available?}
    B -- No --> B1[Friendly 'Demo paused for today'<br/>+ watch demo video / sign in with own key]
    B -- Yes --> C[Pick preset:<br/>AI Engineer · Data Engineer · ML Engineer]
    C --> D[Turnstile check + guest session issued]
    D --> E[Consent screen<br/>recording · AI evaluation · retention]
    E -->|Decline recording| E1[Continue with recording off]
    E -->|Accept| F[Device check<br/>mic permission · level meter · speaker test]
    E1 --> F
    F -->|Mic denied/unavailable| F1[Offer text-only mode]
    F -->|OK| G[Interview room — voice]
    F1 --> G2[Interview room — text]
    G --> H[AI greets, 5-min condensed interview<br/>intro → 2 technical Qs → 1 behavioral → wrap-up]
    G2 --> H
    H --> I[Interview ends → 'Generating your report' progress]
    I --> J[Scorecard report<br/>radar · evidence quotes · study plan]
    J --> K[CTA: Sign up to save · Star on GitHub · View architecture]
```

**Notes**
- Guest data is kept for 24 hours and then purged, unless the visitor signs up and claims the session.
- The Brain panel and latency HUD are **on by default in the demo**, because they show the engineering depth.

---

## UF-02 — Candidate practice interview (signed-in)
**Persona:** P1 Andrew · **Covers:** FR-SETUP-01..07, FR-AGENT-*, FR-CODE-*, FR-EVAL-*, FR-ACC-04

```mermaid
flowchart TD
    A[Dashboard] --> B[New interview]
    B --> C[Step 1: Role, seniority, type, duration, persona]
    C --> D[Step 2: Paste JD — optional]
    D -->|JD provided| D1[Extract competency matrix → editable chips + weights]
    D -->|Skip| D2[Use role template matrix]
    D1 --> E[Step 3: Upload résumé — optional]
    D2 --> E
    E -->|Uploaded| E1[Parse → show extracted highlights for confirmation]
    E --> F[Step 4: Interview plan preview<br/>stages · time · competencies]
    E1 --> F
    F --> G[Consent + device check]
    G --> H[Interview room]
    H --> I[Report]
    I --> J[History & progress trend]
```

### UF-02a — Inside the interview room (state flow)

```mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> Intro: agent joined
    Intro --> ResumeDeepDive
    ResumeDeepDive --> Technical
    Technical --> Coding: type includes coding
    Technical --> Behavioral: no coding stage
    Coding --> Behavioral
    Behavioral --> CandidateQuestions
    CandidateQuestions --> WrapUp
    WrapUp --> [*]

    state Technical {
        [*] --> AskQuestion
        AskQuestion --> ListenAnswer
        ListenAnswer --> AssessSignal
        AssessSignal --> FollowUpProbe: signal insufficient
        AssessSignal --> AdjustDifficulty: signal sufficient
        FollowUpProbe --> ListenAnswer
        AdjustDifficulty --> AskQuestion: competencies remaining & time left
        AdjustDifficulty --> [*]: covered or stage time up
    }
```

**Turn-level behavior**
1. The candidate speaks → live captions appear → the turn detector decides the candidate has finished.
2. The agent streams a response, and TTS starts on the first sentence.
3. If the candidate interrupts, TTS stops within 300 ms and the agent listens.
4. "Can you repeat that?" → the agent rephrases the question instead of reading it out verbatim.
5. After 8 s of silence in the coding stage → the agent offers to talk the problem through. After 20 s → it offers a level-1 hint.

### UF-02b — Coding stage

```mermaid
sequenceDiagram
    actor C as Candidate
    participant W as Web (Monaco)
    participant API as FastAPI
    participant J as Judge0
    participant AG as Voice Agent
    AG->>C: Presents problem (voice) + problem panel shown
    C->>W: Writes code
    W-->>API: Debounced snapshot (every 10s / on run)
    API-->>AG: Snapshot event (Redis)
    C->>W: Click Run
    W->>API: POST /code/run (sample tests)
    API->>J: Submit
    J-->>API: Results
    API-->>W: Pass/fail per test
    API-->>AG: Run result event
    AG->>C: "Looks like the empty-array case fails — what happens when..."
    C->>W: Submit
    W->>API: POST /code/submit (hidden tests)
    API-->>AG: Final result → transition to Behavioral
```

---

## UF-03 — Report review and evidence navigation
**Persona:** P1, P3 · **Covers:** FR-EVAL-02..07

```mermaid
flowchart LR
    A[Report: overall recommendation + confidence] --> B[Competency radar]
    B --> C[Competency card: score, rationale]
    C --> D[Evidence quote chip]
    D -->|click| E[Replay jumps to timestamp<br/>audio + transcript highlight + code snapshot]
    A --> F[Export PDF]
    A --> G[Create share link<br/>expires in 7/30 days]
    A --> H[Study plan: topics + resources]
```

---

## UF-04 — Recruiter: create role → invite → review (R2)
**Persona:** P2 Rahul, P3 Khatija · **Covers:** FR-REC-01..05

```mermaid
flowchart TD
    A[Recruiter signs up] --> B[Create organization]
    B --> C[New job profile: paste JD]
    C --> D[Review competency matrix + weights]
    D --> E[Choose interview template<br/>type · duration · persona · coding problem pool]
    E --> F[Invite candidates<br/>unique links · optional email]
    F --> G[Candidate completes UF-02 via invite link<br/>no hire recommendation shown to candidate]
    G --> H[Pipeline dashboard<br/>status · score · recommendation]
    H --> I[Open report → evidence → replay]
    H --> J[Compare 2–4 candidates]
    I --> K[Add human notes + decision override]
    K --> L[Decision stored separately from AI recommendation]
```

---

## UF-05 — Sign up / sign in / claim guest session
**Covers:** FR-ACC-02, FR-ACC-03

```mermaid
flowchart TD
    A[Sign in] --> B{Method}
    B --> B1[Google / GitHub OAuth]
    B --> B2[Email magic link]
    B1 --> C[First login?]
    B2 --> C
    C -- Yes --> D[Choose role: Candidate or Recruiter]
    C -- No --> E[Dashboard]
    D --> F{Guest session cookie present?}
    F -- Yes --> G[Claim guest interview + report into account]
    F -- No --> E
    G --> E
```

---

## UF-06 — Account and data deletion
**Covers:** FR-ACC-05, NFR-RAI-01

```mermaid
flowchart LR
    A[Settings → Privacy] --> B[Download my data — JSON + audio links]
    A --> C[Delete an interview]
    A --> D[Delete account]
    D --> E[Confirm by typing DELETE]
    E --> F[Async purge job: DB rows, R2 objects, Langfuse traces]
    F --> G[Confirmation email + signed-out]
```

---

## Edge and failure flows

| ID | Trigger | System behavior | User sees |
|---|---|---|---|
| EF-01 | Mic permission denied | Detect `NotAllowedError` | Instructions to enable the mic + a "Continue in text mode" button |
| EF-02 | Network drop mid-interview | LiveKit reconnect; interview state is restored from the DB/Redis checkpoint | A "Reconnecting…" banner; the agent resumes with "Welcome back — we were discussing…" |
| EF-03 | Disconnect lasting > 2 minutes | Interview marked `interrupted`; partial report possible | "Resume interview" (within 24 h) or "Generate partial report" |
| EF-04 | Primary LLM error/timeout | Gateway fails over to the fallback model | Nothing (seamless); logged and traced |
| EF-05 | TTS provider down | Agent switches to text responses | A banner: "Voice temporarily unavailable — the interviewer will reply in text" |
| EF-06 | STT provider down | Switch to text input | A banner + the text input box gets focus |
| EF-07 | Judge0 unavailable or rate-limited | Run button disabled, with a reason | "Code runner busy — explain your approach verbally; it'll be evaluated on reasoning" |
| EF-08 | Demo budget exhausted mid-day | New demos blocked; running ones finish | A "Demo paused" page with the video and a bring-your-own-key option |
| EF-09 | Interview time up mid-answer | The agent waits for the end of the turn, then wraps up | A graceful closing statement |
| EF-10 | Candidate attempts prompt injection | Treated as data; a neutral redirect | "Let's keep going with the interview" — logged as an event |
| EF-11 | Report generation fails | Up to 3 retries, then dead-letter + admin alert | "Your report is taking longer than usual — we'll email you" / a retry button |
| EF-12 | Unsupported browser (no WebRTC) | Feature detection | A notice recommending Chrome, Firefox or Safari, plus text mode |
| EF-13 | Upload is too large or the wrong type | Client-side and server-side validation | An inline error with the limits |
| EF-14 | Tab hidden during interview | Integrity signal logged (R2); the agent doesn't react | Nothing during the interview; a neutral note in the report |
