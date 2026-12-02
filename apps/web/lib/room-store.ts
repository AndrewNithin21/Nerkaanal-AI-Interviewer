import { create } from "zustand";

import type { ApiError, Turn } from "./api/client";
import { sendMessage } from "./api/messages";

/** An answer whose reply was not confirmed. The server may still have saved both. */
type Unconfirmed = { text: string; afterSeq: number };

type RoomState = {
  draft: string;
  /** The answer being sent, shown until the saved transcript includes it. */
  pending: string | null;
  /** The interviewer's reply so far. */
  reply: string;
  error: ApiError | null;
  unconfirmed: Unconfirmed | null;
  setDraft: (draft: string) => void;
  /** `loadTurns` refetches the saved transcript, or returns null if it can't be reached. */
  send: (
    interviewId: string,
    lastSeq: number,
    loadTurns: () => Promise<Turn[] | null>,
  ) => Promise<void>;
  reset: () => void;
};

const EMPTY = { draft: "", pending: null, reply: "", error: null, unconfirmed: null };

const wasAnswered = (turns: Turn[] | null, { afterSeq }: Unconfirmed) =>
  turns?.some((turn) => turn.seq > afterSeq && turn.speaker === "interviewer") ?? false;

/** Bumped by `reset`, so that a reply still running for a room the user left is ignored. */
let visit = 0;

/** Live state of the interview room. Saved turns come from the server via TanStack Query. */
export const useRoom = create<RoomState>((set, get) => ({
  ...EMPTY,
  setDraft: (draft) => set({ draft }),
  send: async (interviewId, lastSeq, loadTurns) => {
    const text = get().draft.trim();
    if (!text || get().pending !== null) return;
    const thisVisit = visit;
    const update = (patch: Partial<RoomState>) => {
      if (thisVisit === visit) set(patch);
    };

    const unconfirmed = get().unconfirmed;
    set({ draft: "", pending: text, reply: "", error: null });
    if (unconfirmed && wasAnswered(await loadTurns(), unconfirmed)) {
      const draft = text === unconfirmed.text ? "" : text; // an edited answer stays in the box
      update({ draft, pending: null, unconfirmed: null });
      return;
    }

    const attempt = unconfirmed ?? { text, afterSeq: lastSeq };
    let error: ApiError | null = null;
    try {
      await sendMessage(interviewId, text, (delta) => update({ reply: get().reply + delta }));
    } catch (cause) {
      error = cause as ApiError;
    }
    const turns = await loadTurns();
    if (error && !wasAnswered(turns, attempt)) {
      update({ draft: text, pending: null, reply: "", error, unconfirmed: { ...attempt, text } });
    } else {
      update({ pending: null, reply: "", unconfirmed: null });
    }
  },
  reset: () => {
    visit += 1;
    set(EMPTY);
  },
}));
