# ADR-0002: LiveKit Agents for the real-time voice pipeline

- **Status:** Accepted
- **Date:** 2026-12-01

## Context
We need full-duplex, low-latency (p50 ≤ 1.2 s) voice with barge-in, semantic turn detection, reconnection, and pluggable STT/TTS/LLM. It must run on free or very cheap hosting.

## Decision
Use **LiveKit Agents (Python)** with LiveKit Cloud as the SFU and agent host. Plugins:
- Silero VAD
- LiveKit turn detector
- Deepgram STT
- Cartesia TTS

The LLM step delegates to our own `InterviewEngine`, not to a LiveKit LLM plugin directly.

## Alternatives considered

| Option | Why not chosen |
|---|---|
| Custom WebSocket audio pipeline | Months of work to match WebRTC quality (jitter, echo cancellation, reconnection); weak signal compared to using the right tool |
| Pipecat | An excellent framework, but no free hosted agent platform; we'd host the media transport ourselves |
| OpenAI Realtime / speech-to-speech models | Locked to one provider, higher cost, less control over the interview logic and evidence capture |
| Vapi / Retell (managed voice) | Black box; per-minute cost; hides the engineering we want to demonstrate |

## Consequences
- Production-grade media handling and a free development tier.
- We depend on LiveKit. Mitigated because LiveKit is open source and self-hostable (`livekit-server`).
- The agent is a separate deployable from the API, which needs a shared core library (ADR-0008) and an event bus (Redis Streams).
