// Agreed seam: the web flow into the interview room, with a fake API.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { StartInterview } from "@/components/interview/start-interview";
import { Providers } from "@/components/providers";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

afterEach(() => {
  cleanup();
  push.mockClear();
  vi.unstubAllGlobals();
});

test("creates, consents, starts and opens the room, in that order", async () => {
  const paths: string[] = [];
  vi.stubGlobal("fetch", async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init);
    paths.push(new URL(request.url).pathname);
    return Response.json({ id: "abc" }, { status: 200 });
  });
  render(
    <Providers>
      <StartInterview />
    </Providers>,
  );
  const start = screen.getByRole("button", { name: "Start interview" });
  expect(start).toHaveProperty("disabled", true);

  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(start);

  await waitFor(() => expect(push).toHaveBeenCalledWith("/interview/abc"));
  expect(paths).toEqual([
    "/v1/interviews",
    "/v1/interviews/abc/consent",
    "/v1/interviews/abc/start",
  ]);
});

test("shows why it could not start", async () => {
  vi.stubGlobal("fetch", async () => {
    throw new TypeError("Failed to fetch");
  });
  render(
    <Providers>
      <StartInterview />
    </Providers>,
  );
  fireEvent.click(screen.getByRole("checkbox"));
  fireEvent.click(screen.getByRole("button", { name: "Start interview" }));

  expect((await screen.findByRole("alert")).textContent).toContain("reach the server");
});
