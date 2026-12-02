import { api, ApiError, toApiError } from "./client";

/** Sends a text-mode answer and reports the interviewer's reply as it streams in (SSE). */
export async function sendMessage(
  interviewId: string,
  text: string,
  onToken: (delta: string) => void,
): Promise<void> {
  let finished = false;
  try {
    const { data, error } = await api.POST("/v1/interviews/{interview_id}/messages", {
      params: { path: { interview_id: interviewId } },
      body: { text },
      parseAs: "stream",
    });
    if (!data) throw toApiError(error);
    for await (const { event, data: payload } of readEvents(data)) {
      if (event === "token") onToken(payload.delta as string);
      if (event === "error") throw toApiError(payload);
      if (event === "done") finished = true;
    }
  } catch (error) {
    if (error instanceof ApiError) throw error;
  }
  if (!finished) {
    throw new ApiError("The connection was lost. Your progress is saved, please try again.");
  }
}

async function* readEvents(body: ReadableStream<Uint8Array>) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      buffer = (buffer + decoder.decode(value, { stream: true })).replaceAll("\r\n", "\n");
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() ?? "";
      for (const block of blocks) {
        const event = /^event: (.*)$/m.exec(block)?.[1];
        const data = /^data: (.*)$/m.exec(block)?.[1];
        if (event && data) {
          yield { event, data: JSON.parse(data) as Record<string, unknown> };
        }
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined);
  }
}
