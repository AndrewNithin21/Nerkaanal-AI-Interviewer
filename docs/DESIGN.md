# Nerkaanal AI — Design & UI/UX Guidelines

| Field | Value |
|---|---|
| Status | Draft v0.1 — awaiting review |
| Last updated | 2026-12-01 |
| Related | [PRD](PRD.md) · [USER_FLOWS](USER_FLOWS.md) · [ACCEPTANCE_CRITERIA](ACCEPTANCE_CRITERIA.md) |

---

## 1. Brand

### 1.1 Name and story
**Nerkaanal** (நேர்காணல்) is Tamil for *interview*. Literally it means *"seeing face to face"*: நேர் (direct, facing) + காணல் (seeing).

The product's promise follows from the name: an AI that **sees the candidate directly and shows them what it saw**, with evidence behind every judgment.

- **Wordmark:** `nerkaanal` in lowercase, plus a small `AI` badge. The Tamil script நேர்காணல் is used as a secondary mark (the landing hero, the footer, the about page).
- **Taglines:**
  - Primary: *"Interviews that show their work."*
  - Alternate: *"Every verdict, with evidence."*
- **Logo concept:** two facing arcs, like two people across a table, that together form a voice waveform. In the middle, a single dot: the evidence point. It works as a 16 px favicon.

### 1.2 Voice and tone

| Context | Tone | Example |
|---|---|---|
| Marketing / landing | Confident, precise, a little warm | "Practice with an interviewer that explains every score." |
| In-interview (AI) | Professional, encouraging, never sycophantic | "Good — let's push on that. What happens when the partition count changes?" |
| Feedback / report | Direct, specific, kind | "You identified the bottleneck but didn't quantify it. Next time, estimate QPS first." |
| Errors | Calm, actionable, never blames the user | "We lost your connection. Reconnecting — your progress is saved." |

**Rules:** no exclamation-mark spam, no emoji in product UI, use the second person ("you"), keep sentences ≤ 20 words in UI copy.

---

## 2. Design principles
1. **Evidence over assertion.** Every score, label and claim in the UI can be clicked through to its source.
2. **Calm under pressure.** Interviews are stressful, so the interview room is minimal, low-contrast at the edges, and has no distracting motion.
3. **Show the machine (optionally).** Transparency (the Brain panel and latency HUD) is a first-class feature, but toggleable, never forced on the candidate.
4. **Voice-first, never voice-only.** Every voice interaction has a text equivalent.
5. **Fast is a feature.** Optimistic UI, skeletons instead of spinners, and streaming everywhere.

---

## 3. Design tokens

Tokens are defined once in `apps/web/app/globals.css` as CSS variables and mapped into Tailwind (`tailwind.config.ts`). shadcn/ui consumes them.

### 3.1 Color

The palette is **Ink & Turmeric**: deep indigo-ink neutrals with a warm turmeric accent, a quiet nod to South Indian craft (kolam, brass, turmeric).

| Token | Light | Dark | Usage |
|---|---|---|---|
| `--background` | `#FAFAF7` | `#0B0D14` | Page background |
| `--surface` | `#FFFFFF` | `#12151F` | Cards, panels |
| `--surface-2` | `#F2F2EE` | `#1A1E2B` | Nested surfaces, code-editor chrome |
| `--border` | `#E4E4DE` | `#262B3A` | Dividers, inputs |
| `--foreground` | `#14161F` | `#ECEDF2` | Primary text |
| `--muted-foreground` | `#5B5F6E` | `#9599A8` | Secondary text |
| `--primary` (Ink) | `#2B2F8F` | `#8B90F7` | Primary actions, links, focus |
| `--primary-foreground` | `#FFFFFF` | `#0B0D14` | Text on primary |
| `--turmeric` | `#E0A100` | `#F5B82E` | Brand accent: highlights, evidence markers, the "speaking" state. Named `--turmeric` because shadcn/ui reserves `--accent` for subtle hover backgrounds (mapped to `--surface-2`). |
| `--success` | `#1F8A55` | `#3FCF8E` | Tests passed, strong signal |
| `--warning` | `#B76E00` | `#F0A63A` | Hints used, partial signal |
| `--danger` | `#C2362F` | `#F2685F` | Failures, destructive actions |
| `--info` | `#2563A8` | `#6AA8F0` | Neutral notices, integrity signals |

**Score scale (1–5)**, colorblind-safe and used on the radar and competency chips:
`1 #C2362F · 2 #D9792B · 3 #C9A227 · 4 #5B9E4D · 5 #1F8A55`.
A score is always shown with its **number and label** as well as the color.

**Readiness levels:**
- Not Yet Ready = danger
- Developing = warning
- Interview-Ready = success
- Strong = primary

### 3.2 Typography

| Role | Font | Notes |
|---|---|---|
| UI / body | **Inter** (variable) | `font-feature-settings: "cv11","ss01"` |
| Display / headings | **Fraunces** (variable, opsz) | Landing and report headings only, for editorial gravitas |
| Code / data | **JetBrains Mono** | Editor, latency HUD, IDs |
| Tamil | **Noto Sans Tamil** / **Mukta Malar** | The நேர்காணல் mark and future Tamil localization |

Type scale (rem, 1.25 ratio): `0.75 · 0.875 · 1 · 1.125 · 1.25 · 1.563 · 1.953 · 2.441 · 3.052`. Body text is 1 rem with a 1.6 line-height. Line length is capped at 72ch.

### 3.3 Spacing, radius, elevation, motion
- **Spacing:** a 4 px base, using Tailwind's default scale. Section rhythm on the landing page is `py-24`.
- **Radius:** `--radius: 0.75rem` (cards), `0.5rem` (inputs, buttons), `9999px` (pills, the voice orb).
- **Elevation:** prefer borders to shadows. One shadow token: `0 1px 2px rgb(0 0 0 / .06), 0 8px 24px rgb(0 0 0 / .06)`.
- **Motion:**

  | Token | Duration | Curve | Use |
  |---|---|---|---|
  | `--ease-out` | — | `cubic-bezier(.2,.8,.2,1)` | Default easing |
  | `--dur-fast` | 120 ms | — | Hover, press |
  | `--dur-base` | 200 ms | — | Panels |
  | `--dur-slow` | 400 ms | — | Page transitions |

  The voice orb uses a spring (Framer Motion). All non-essential motion turns off under `prefers-reduced-motion`.

### 3.4 Iconography and illustration
- **Lucide** icons, 1.5 px stroke, 16 or 20 px.
- Illustration style is line art in Ink, with Turmeric spot color and an optional subtle kolam dot-grid pattern as a background texture on the landing page and empty states, at ≤ 6% opacity.

---

## 4. Layout and grid
- **Breakpoints:** `sm 640 · md 768 · lg 1024 · xl 1280 · 2xl 1536`.
- **App shell (signed in):**
  - A left sidebar, 240 px, that collapses to 64 px.
  - A top bar with the org switcher and user menu.
  - Content max-width 1200 px.
- **Interview room:** a full-bleed, distraction-free layout. No app shell.
- **Landing:** a 12-column grid with max-width 1200 px.

---

## 5. Key screens (wireframes)

### 5.1 Landing page
```
┌───────────────────────────────────────────────────────────────┐
│ nerkaanal·AI                     Docs  GitHub ★  Sign in       │
├───────────────────────────────────────────────────────────────┤
│   நேர்காணல்                                                     │
│   Interviews that show their work.                             │
│   Real-time voice AI interviewer for AI, ML & Data roles —     │
│   every score backed by evidence.                              │
│   [ ▶ Try a 5-min interview ]   [ Watch 90s demo ]             │
│   ┌──────────── live product preview (looping video) ───────┐ │
│   └─────────────────────────────────────────────────────────┘ │
├───────────────────────────────────────────────────────────────┤
│ How it works: Setup → Voice interview → Live code → Evidence   │
│ Feature grid: Brain panel · Latency HUD · Evidence replay ...  │
│ "Under the hood": architecture diagram + eval scores + p50 ms  │
│ Open-source CTA · Footer (Responsible AI · Model card · GitHub)│
└───────────────────────────────────────────────────────────────┘
```

### 5.2 Setup wizard (4 steps, stepper at the top)
Role & format → Job description (optional) → Résumé (optional) → Plan preview.
- The competency matrix appears as editable chips with weight sliders.
- The plan preview is a vertical timeline of stages with their minutes.

### 5.3 Interview room: voice mode (the centerpiece)
```
┌──────────────────────────────────────────────────────────────────────┐
│ ● REC  Stage: Technical (2/6) ▓▓▓▓░░░░  12:41 left   [Brain] [HUD] ⋯ │
├───────────────────────────────────────┬──────────────────────────────┤
│                                       │ INTERVIEWER'S BRAIN (toggle) │
│              ◯  voice orb             │ Stage: Technical             │
│        (reacts to who is speaking)    │ Coverage: RAG ▓▓▓░ Evals ▓░░ │
│                                       │ Why this Q: résumé mentions  │
│  "How would you evaluate a RAG        │  'built RAG chatbot'         │
│   pipeline before shipping it?"       │ Next probe: retrieval metrics│
│                                       │──────────────────────────────│
│  ── live captions / transcript ──     │ LATENCY HUD                  │
│  You: I'd start with a golden set...  │ STT 180ms · TTFT 420 · TTS 160│
├───────────────────────────────────────┴──────────────────────────────┤
│ [🎙 Mute]  [⌨ Switch to text]  [⏸ Need a moment]        [End interview]│
└──────────────────────────────────────────────────────────────────────┘
```

### 5.4 Interview room: coding stage
The layout is split. On the left (40%) are the problem statement, examples and the compact voice orb with captions. On the right (60%) is the Monaco editor, with a language selector, Run, Submit and a test-results drawer.

### 5.5 Report
```
┌──────────────────────────────────────────────────────────────┐
│ AI Engineer · Mid · 30 min · 1 Dec 2026        [PDF] [Share] │
│ ┌ Readiness: INTERVIEW-READY (confidence: medium) ─────────┐ │
│ │ 2-sentence summary                                        │ │
│ └───────────────────────────────────────────────────────────┘ │
│ [ Radar chart ]     Strengths ✓ ✓ ✓   Growth areas △ △        │
│ Competency cards: score · rationale · "evidence" chips (🟡)   │
│ Coding: tests 7/9 · complexity O(n log n) · hints used: 1     │
│ Study plan: 5 targeted topics with resources                  │
│ Replay: audio scrubber + synced transcript + code timeline    │
│ ⓘ AI-generated, advisory. Limitations · How scoring works     │
└──────────────────────────────────────────────────────────────┘
```

### 5.6 Recruiter dashboard (R2)
- A table: candidate · role · status · readiness/recommendation · per-competency mini-bars · date.
- Filter and sort controls, plus a compare-selection checkbox.
- The compare view shows overlaid radar charts with columns per competency.

---

## 6. Voice UI states

The voice orb is the emotional center of the product. Each state has a distinct visual, an ARIA live announcement and a caption cue.

| State | Visual | Color | ARIA live (polite) |
|---|---|---|---|
| `connecting` | Slow pulse, dotted ring | muted | "Connecting to your interviewer" |
| `listening` | Orb breathes with the candidate's mic amplitude | primary | "Listening" |
| `thinking` | Three orbiting dots (≤ 2 s typical) | primary/60% | "Interviewer is thinking" |
| `speaking` | Waveform ripple driven by TTS audio | turmeric | Captions stream; the state itself isn't announced |
| `interrupted` | Quick contract animation (150 ms) → listening | turmeric → primary | — |
| `paused` ("Need a moment") | Static ring with a timer | muted | "Paused. Take your time." |
| `reconnecting` | Dashed spinning ring + banner | warning | "Reconnecting, your progress is saved" |
| `ended` | Orb settles to a dot | success | "Interview complete. Generating your report." |

---

## 7. Components (shadcn/ui based)

- **Base components:** Button, Input, Textarea, Select, Dialog, Sheet, Tabs, Tooltip, Toast (Sonner), Badge, Card, Progress, Skeleton, Table, Command (⌘K).
- **Custom components:**
  - `VoiceOrb`
  - `CaptionStream`
  - `StageProgress`
  - `BrainPanel`
  - `LatencyHUD`
  - `CompetencyChip`
  - `ScoreBadge`
  - `EvidenceChip`: turmeric underline; click → replay jump
  - `RadarChart`
  - `ReplayTimeline`
  - `CodeWorkspace`
  - `TestResultsDrawer`
  - `ConsentCard`
  - `DeviceCheck`
  - `ReadinessBanner`
- **Button hierarchy:** one primary per view. Destructive actions always need a confirm dialog.
- **Charts:** Recharts, themed with the tokens. The radar chart always has a table alternative for screen readers.

---

## 8. States: empty, loading, error
- **Empty:** illustration + one sentence + one primary CTA. For example: "No interviews yet — start your first practice interview."
- **Loading:** skeletons that match the final layout. Long operations, like report generation, show a **step list** ("Transcribing ✓ → Scoring competencies… → Writing study plan"), not a spinner.
- **Error:** inline where possible, plus a toast for transient errors, and a full-page state only on fatal errors. Always offer a recovery action (retry, switch to text mode, contact). Errors show a request ID for support.

---

## 9. Accessibility (WCAG 2.2 AA)
- Contrast ≥ 4.5:1 for text and ≥ 3:1 for UI components. Verified with axe in CI (Playwright + `@axe-core/playwright`).
- Full keyboard operation. Interview shortcuts:
  - `M` mute
  - `T` text mode
  - `P` pause
  - `B` Brain panel
  - `Esc` closes panels
  - `?` shortcut sheet
- Visible focus ring: 2 px `--primary` with a 2 px offset.
- Captions are always on by default in the interview room, with adjustable size.
- Screen readers: the voice state is announced through `aria-live`, and the transcript is a semantic log (`role="log"`).
- No information is conveyed by color alone. Scores always include a number and a label.
- Target size ≥ 24×24 px (WCAG 2.5.8).

---

## 10. Responsive behavior
| Screen | Desktop | Tablet | Mobile |
|---|---|---|---|
| Landing | Full | Full | Single column |
| Setup wizard | Full | Full | Full |
| Interview (voice) | Orb + side panels | Panels become sheets | Orb + captions; panels as bottom sheets |
| Interview (coding) | Split view | Stacked tabs (Problem / Code) | "Coding works best on desktop" notice + still usable |
| Report | Full | Full | Single column; radar above cards |
| Recruiter dashboard | Full | Horizontal scroll table | Card list |

---

## 11. Content guidelines for AI output in the UI
- The interviewer never reveals scores during the interview.
- Feedback in the report:
  - Uses the format **observation → impact → suggestion**.
  - Quotes the candidate verbatim in evidence chips, with a timestamp.
  - Never comments on accent, appearance, voice, or any personal or demographic trait.

---

## 12. Design deliverables checklist
- [ ] Logo SVG (light/dark) + favicon set + OG image (1200×630)
- [ ] Token file (`globals.css`) + Tailwind mapping
- [ ] Storybook (or a `/design` route) showcasing custom components and every voice-orb state
- [ ] Screenshots for README and docs (after Phase 6)
- [ ] 90-second demo video (Phase 9)
