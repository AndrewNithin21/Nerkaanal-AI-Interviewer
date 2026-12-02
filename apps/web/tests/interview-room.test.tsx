// Agreed seam: the interview room as a rendered component, with a fake API and SSE response.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { InterviewRoom } from "@/components/interview/interview-room";
import { Providers } from "@/components/providers";

const ID = "0193a1b2-1234-7abc-9def-123456789012";
const STARTED = "2026-12-02T10:00:00Z";

const interview = {
  id: ID,
  mode: "practice",
  preset: null,
  status: "live",
  current_stage: "intro",
  config: {},
  plan: {
    plan_version: 1,
    total_minutes: 15,
    stages: [
      { stage: "intro", minutes: 1.5, competencies: [] },
      { stage: "technical", minutes: 12, competencies: ["rag_systems"] },
      { stage: "wrap_up", minutes: 1.5, competencies: [] },
    ],
  },
  started_at: STARTED,
  ended_at: null as string | null,
  end_reason: null as string | null,
  created_at: STARTED,
  time_left_s: 900 as number | null,
};

const turn = (seq: number, speaker: string, text: string) => ({
  id: `turn-${seq}`,
  seq,
  speaker,
  stage: "intro",
  text,
  start_offset_ms: 0,
  end_offset_ms: 0,
  interrupted: false,
});

/** An SSE body the test writes to event by event. */
function fakeStream() {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  return {
    response: new Response(body, { headers: { "content-type": "text/event-stream" } }),
    send: (raw: string) => controller.enqueue(new TextEncoder().encode(raw)),
    close: () => controller.close(),
  };
}

const sse = (event: string, data: unknown) =>
  `event: ${event}\r\ndata: ${JSON.stringify(data)}\r\n\r\n`;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": status < 400 ? "application/json" : "application/problem+json" },
  });

let server: {
  offline: boolean;
  interview: typeof interview;
  turns: ReturnType<typeof turn>[];
  onMessage: () => Response;
  calls: { method: string; path: string; body: string }[];
};

beforeEach(() => {
  // As in current Chromium (jsdom has no scrollIntoView): the result is a promise.
  Element.prototype.scrollIntoView = () => Promise.resolve();
  vi.useFakeTimers({ now: new Date(STARTED), toFake: ["Date", "setInterval", "clearInterval"] });
  server = {
    offline: false,
    interview: { ...interview },
    turns: [turn(1, "interviewer", "Welcome. Tell me about yourself?")],
    onMessage: () => json({}, 500),
    calls: [],
  };
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init);
    const path = new URL(request.url).pathname;
    server.calls.push({ method: request.method, path, body: await request.clone().text() });
    if (server.offline) throw new TypeError("Failed to fetch");
    if (path.endsWith("/transcript")) return json({ items: server.turns, next_cursor: null });
    if (path.endsWith("/messages")) return server.onMessage();
    if (path.endsWith("/end")) {
      server.interview = { ...server.interview, status: "completed", end_reason: "user_ended" };
      return json(server.interview);
    }
    return json(server.interview);
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function openRoom() {
  render(
    <Providers>
      <InterviewRoom id={ID} />
    </Providers>,
  );
  await screen.findByText(/Welcome/);
}

function answer(text: string) {
  fireEvent.change(screen.getByLabelText("Your answer"), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
}

test("shows the transcript, the current stage and the time left", async () => {
  await openRoom();

  expect(within(screen.getByRole("log")).getByText(/Welcome/)).toBeDefined();
  const current = screen.getByText("Intro").closest("li");
  expect(current?.getAttribute("aria-current")).toBe("step");
  expect(screen.getByText("15:00 left")).toBeDefined();
});

test("streams the reply into the transcript as it arrives", async () => {
  const stream = fakeStream();
  server.onMessage = () => stream.response;
  await openRoom();

  answer("I build data platforms.");
  await screen.findByText("I build data platforms.");
  expect(screen.getByRole("button", { name: "Send" })).toHaveProperty("disabled", true);

  stream.send(sse("turn.accepted", { turn_id: "turn-2", seq: 2 }));
  const token = sse("token", { delta: "Good work. " });
  stream.send(token.slice(0, 15)); // chunks can split anywhere
  stream.send(token.slice(15) + sse("token", { delta: "What is RAG?" }));
  expect(await screen.findByText("Good work. What is RAG?")).toBeDefined();

  server.turns = [
    ...server.turns,
    turn(2, "candidate", "I build data platforms."),
    turn(3, "interviewer", "Good work. What is RAG?"),
  ];
  server.interview = { ...server.interview, current_stage: "technical" };
  stream.send(sse("turn.completed", { turn_id: "turn-3", seq: 3 }) + sse("done", {}));
  stream.close();

  await waitFor(() =>
    expect(screen.getByText("Technical").closest("li")?.getAttribute("aria-current")).toBe("step"),
  );
  expect(screen.getAllByText("Good work. What is RAG?")).toHaveLength(1);
  expect(screen.getAllByText("I build data platforms.")).toHaveLength(1);
  expect(screen.getByLabelText("Your answer")).toHaveProperty("value", "");
});

test("a failed reply keeps the answer so it can be sent again", async () => {
  const stream = fakeStream();
  server.onMessage = () => stream.response;
  await openRoom();
  answer("My answer");
  stream.send(
    sse("turn.accepted", { turn_id: "t", seq: 2 }) +
      sse("error", { detail: "The interviewer could not reply.", request_id: "req-9" }),
  );
  stream.close();

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("The interviewer could not reply.");
  expect(alert.textContent).toContain("req-9");
  await waitFor(() =>
    expect(screen.getByLabelText("Your answer")).toHaveProperty("value", "My answer"),
  );
});

test("a rejected message shows the API's explanation", async () => {
  server.onMessage = () => json({ detail: "Still replying.", request_id: "req-1" }, 409);
  await openRoom();

  answer("Too fast");

  expect((await screen.findByRole("alert")).textContent).toContain("Still replying.");
});

test("a stream that stops without finishing is reported", async () => {
  const stream = fakeStream();
  server.onMessage = () => stream.response;
  await openRoom();
  answer("My answer");
  stream.send(sse("token", { delta: "Good" }));
  stream.close();

  expect((await screen.findByRole("alert")).textContent).toContain("connection");
});

test("Enter sends and Shift+Enter does not", async () => {
  server.onMessage = () => json({ detail: "x" }, 409);
  await openRoom();
  const box = screen.getByLabelText("Your answer");
  fireEvent.change(box, { target: { value: "hello" } });

  fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
  expect(server.calls.some((c) => c.path.endsWith("/messages"))).toBe(false);

  fireEvent.keyDown(box, { key: "Enter" });
  await waitFor(() => {
    const sent = server.calls.find((c) => c.path.endsWith("/messages"));
    expect(JSON.parse(sent?.body ?? "{}")).toEqual({ text: "hello" });
  });
});

test("ending asks for confirmation first", async () => {
  await openRoom();

  fireEvent.click(screen.getByRole("button", { name: "End interview" }));
  fireEvent.click(screen.getByRole("button", { name: "Keep going" }));
  expect(server.calls.some((c) => c.path.endsWith("/end"))).toBe(false);

  fireEvent.click(screen.getByRole("button", { name: "End interview" }));
  fireEvent.click(screen.getByRole("button", { name: "Yes, end it" }));

  expect(await screen.findByText(/Interview complete/)).toBeDefined();
  expect(screen.queryByLabelText("Your answer")).toBeNull();
});

test("the interview ends by itself shortly after the time is up", async () => {
  await openRoom();

  await act(async () => vi.advanceTimersByTime(15 * 60_000));
  expect(screen.getByText(/Time is up/)).toBeDefined();
  expect(server.calls.some((c) => c.path.endsWith("/end"))).toBe(false);

  await act(async () => vi.advanceTimersByTime(46_000));
  expect(await screen.findByText(/Interview complete/)).toBeDefined();
  expect(server.calls.filter((c) => c.path.endsWith("/end"))).toHaveLength(1);
});

test("a wrong computer clock does not change the time left", async () => {
  vi.setSystemTime(new Date("2026-12-02T10:20:00Z"));
  await openRoom();

  expect(screen.getByText("15:00 left")).toBeDefined();
});

test("a failed automatic end is tried again", async () => {
  await openRoom();
  server.offline = true;
  await act(async () => vi.advanceTimersByTime(15 * 60_000 + 46_000));
  await screen.findByRole("alert");

  server.offline = false;
  await act(async () => vi.advanceTimersByTime(16_000));

  expect(await screen.findByText(/Interview complete/)).toBeDefined();
});

test("a lost connection keeps the room on screen, with a way to reload it", async () => {
  await openRoom();
  server.offline = true;

  answer("My answer");

  expect((await screen.findByRole("alert")).textContent).toContain("connection");
  expect(screen.getByText(/Welcome/)).toBeDefined();
  expect(screen.getByLabelText("Your answer")).toHaveProperty("value", "My answer");
});

test("an answer the server already replied to is not sent twice", async () => {
  await openRoom();
  server.offline = true;
  answer("My answer");
  await screen.findByRole("alert");
  server.offline = false;
  server.turns = [
    ...server.turns,
    turn(2, "candidate", "My answer"),
    turn(3, "interviewer", "Good. And then?"),
  ];
  const sentBefore = server.calls.filter((c) => c.path.endsWith("/messages")).length;

  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  expect(await screen.findByText("Good. And then?")).toBeDefined();
  await waitFor(() => expect(screen.getByLabelText("Your answer")).toHaveProperty("value", ""));
  expect(server.calls.filter((c) => c.path.endsWith("/messages"))).toHaveLength(sentBefore);
});

test("a reply that was saved before the connection dropped clears the answer", async () => {
  const stream = fakeStream();
  server.onMessage = () => stream.response;
  await openRoom();
  answer("My answer");
  stream.send(sse("token", { delta: "Good. " }));
  await screen.findByText("Good.");
  server.turns = [
    ...server.turns,
    turn(2, "candidate", "My answer"),
    turn(3, "interviewer", "Good. "),
  ];
  stream.close();

  await waitFor(() => expect(screen.getByLabelText("Your answer")).toHaveProperty("value", ""));
  expect(screen.queryByRole("alert")).toBeNull();
});

test("a reply still streaming in another interview does not leak into this one", async () => {
  const stream = fakeStream();
  server.onMessage = () => stream.response;
  await openRoom();
  answer("For the first interview");
  stream.send(sse("token", { delta: "First " }));
  await screen.findByText("First");
  cleanup();
  await openRoom();

  stream.send(sse("token", { delta: "leaked" }) + sse("error", { detail: "leaked error" }));
  stream.close();
  await act(async () => new Promise((resolve) => setTimeout(resolve, 20)));

  expect(screen.queryByText(/leaked/)).toBeNull();
  expect(screen.getByLabelText("Your answer")).toHaveProperty("value", "");
});

test("a missing interview is explained", async () => {
  vi.stubGlobal("fetch", async () => json({ detail: "Interview not found." }, 404));
  render(
    <Providers>
      <InterviewRoom id={ID} />
    </Providers>,
  );

  expect((await screen.findByRole("alert")).textContent).toContain("Interview not found.");
});
