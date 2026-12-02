"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { memo, useEffect, useRef, useState, type KeyboardEvent } from "react";

import { api, unwrap, type ApiError, type Interview, type Turn } from "@/lib/api/client";
import { useRoom } from "@/lib/room-store";
import { cn } from "@/lib/utils";

import { ErrorMessage } from "./error-message";
import { StageProgress } from "./stage-progress";

const MAX_ANSWER_CHARS = 4000;
/** After the time is up, the candidate may still finish the answer they are writing. */
const GRACE_SECONDS = 45;
const END_RETRY_SECONDS = 15;

export function InterviewRoom({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const path = { params: { path: { interview_id: id } } };
  const interview = useQuery<Interview, ApiError>({
    queryKey: ["interview", id],
    queryFn: () => unwrap(api.GET("/v1/interviews/{interview_id}", path)),
  });
  const transcript = useQuery<Turn[], ApiError>({
    queryKey: ["interview", id, "transcript"],
    queryFn: async () =>
      (await unwrap(api.GET("/v1/interviews/{interview_id}/transcript", path))).items,
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["interview", id] });
  const end = useMutation<Interview, ApiError>({
    mutationFn: () => unwrap(api.POST("/v1/interviews/{interview_id}/end", path)),
    onSuccess: refresh,
  });

  const room = useRoom();
  const { reset } = room;
  useEffect(() => reset, [id, reset]);

  const loadError = interview.error ?? transcript.error;
  if (!interview.data || !transcript.data) {
    return loadError ? <ErrorMessage error={loadError} onRetry={refresh} /> : <RoomSkeleton />;
  }

  const live = interview.data.status === "live";
  const lastSeq = transcript.data.at(-1)?.seq ?? 0;
  const loadTurns = async () => {
    const [turns] = await Promise.all([transcript.refetch(), interview.refetch()]);
    return turns.isSuccess ? turns.data : null;
  };
  const send = () => room.send(id, lastSeq, loadTurns);
  return (
    <div className="flex flex-1 flex-col gap-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <StageProgress interview={interview.data} />
        {live && (
          <TimeLeft
            endsAt={interview.dataUpdatedAt + (interview.data.time_left_s ?? 0) * 1000}
            busy={room.pending !== null}
            onTimeUp={end.mutate}
          />
        )}
      </header>
      <Transcript turns={transcript.data} pending={room.pending} reply={room.reply} />
      {room.error && <ErrorMessage error={room.error} />}
      {end.error && <ErrorMessage error={end.error} />}
      {loadError && !room.error && !end.error && (
        <ErrorMessage error={loadError} onRetry={refresh} />
      )}
      {live ? (
        <>
          <AnswerBox
            value={room.draft}
            busy={room.pending !== null}
            onChange={room.setDraft}
            onSend={send}
          />
          <EndButton onConfirm={() => end.mutate()} />
        </>
      ) : (
        <p className="font-medium">
          {interview.data.status === "completed"
            ? "Interview complete. Thank you for your time."
            : "This interview has not started yet."}
        </p>
      )}
    </div>
  );
}

function RoomSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading interview" className="flex flex-col gap-4">
      <div className="h-8 rounded-full bg-muted" />
      <div className="h-64 rounded-lg bg-muted" />
    </div>
  );
}

// Memoized: the room re-renders on every keystroke in the answer box.
const Transcript = memo(function Transcript(props: {
  turns: Turn[];
  pending: string | null;
  reply: string;
}) {
  const { turns, pending, reply } = props;
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => {
    void bottom.current?.scrollIntoView({ block: "nearest" });
  }, [turns, pending, reply]);

  // While a reply streams, the saved transcript may already contain the pending answer.
  const last = turns.at(-1);
  const alreadySaved = last?.speaker === "candidate" && last.text === pending;
  return (
    <div
      role="log"
      aria-label="Transcript"
      tabIndex={0}
      className="flex max-h-[60dvh] flex-1 flex-col gap-4 overflow-y-auto rounded-lg border bg-card p-6"
    >
      {turns.map((turn) => (
        <Line key={turn.id} speaker={turn.speaker} text={turn.text} />
      ))}
      {pending && !alreadySaved && <Line speaker="candidate" text={pending} />}
      {pending !== null && (
        <Line speaker="interviewer" text={reply || "Interviewer is thinking…"} />
      )}
      <div ref={bottom} />
    </div>
  );
});

function Line({ speaker, text }: { speaker: Turn["speaker"]; text: string }) {
  const isInterviewer = speaker === "interviewer";
  return (
    <div className={cn("max-w-[72ch]", !isInterviewer && "border-l-2 border-primary pl-4")}>
      <p className="text-xs font-semibold text-muted-foreground">
        {isInterviewer ? "Interviewer" : "You"}
      </p>
      <p className="leading-relaxed whitespace-pre-wrap">{text}</p>
    </div>
  );
}

function AnswerBox(props: {
  value: string;
  busy: boolean;
  onChange: (value: string) => void;
  onSend: () => void;
}) {
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      props.onSend();
    }
  };
  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        props.onSend();
      }}
    >
      <label htmlFor="answer" className="text-sm font-medium">
        Your answer
      </label>
      <textarea
        id="answer"
        rows={4}
        autoFocus
        maxLength={MAX_ANSWER_CHARS}
        value={props.value}
        onChange={(event) => props.onChange(event.target.value)}
        onKeyDown={onKeyDown}
        aria-describedby="answer-help"
        className="rounded-md border bg-card p-3"
      />
      <div className="flex items-center justify-between gap-4">
        <p id="answer-help" className="text-sm text-muted-foreground">
          Enter to send, Shift+Enter for a new line.
        </p>
        <button
          type="submit"
          disabled={props.busy || !props.value.trim()}
          className="rounded-md bg-primary px-5 py-2 font-medium text-primary-foreground disabled:opacity-50"
        >
          Send
        </button>
      </div>
    </form>
  );
}

function EndButton({ onConfirm }: { onConfirm: () => void }) {
  const [asking, setAsking] = useState(false);
  if (!asking) {
    return (
      <button
        type="button"
        onClick={() => setAsking(true)}
        className="self-start rounded-md border px-4 py-2 text-sm hover:bg-accent"
      >
        End interview
      </button>
    );
  }
  return (
    <div
      role="alertdialog"
      aria-label="End the interview?"
      className="flex flex-wrap items-center gap-3 rounded-md border p-4"
    >
      <p>End the interview now? You cannot resume it.</p>
      <button
        type="button"
        autoFocus
        onClick={() => setAsking(false)}
        className="rounded-md border px-4 py-2 text-sm hover:bg-accent"
      >
        Keep going
      </button>
      <button
        type="button"
        onClick={onConfirm}
        className="rounded-md border border-destructive px-4 py-2 text-sm text-destructive"
      >
        Yes, end it
      </button>
    </div>
  );
}

/** `endsAt` comes from the server's remaining time, as the computer's clock may be wrong. */
function TimeLeft(props: { endsAt: number; busy: boolean; onTimeUp: () => void }) {
  const { endsAt, busy, onTimeUp } = props;
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const seconds = Math.ceil((endsAt - now) / 1000);
  const overdue = -seconds - GRACE_SECONDS;
  // Ending is safe to repeat, so keep trying if it fails.
  const attempt = overdue >= 0 && !busy ? Math.floor(overdue / END_RETRY_SECONDS) + 1 : 0;
  useEffect(() => {
    if (attempt > 0) onTimeUp();
  }, [attempt, onTimeUp]);

  if (seconds <= 0) return <p role="status">Time is up. Send your last answer.</p>;
  const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  return <p className="font-mono text-sm">{clock} left</p>;
}
