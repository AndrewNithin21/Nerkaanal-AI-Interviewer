import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export type Interview = components["schemas"]["InterviewOut"];
export type Turn = components["schemas"]["TurnOut"];
export type Stage = components["schemas"]["Stage"];

export const api = createClient<paths>({
  baseUrl: API_BASE_URL,
  fetch: (request: Request) => globalThis.fetch(request),
});

/** A failure we can explain to the user. Built from the API's problem+json body. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly requestId?: string,
  ) {
    super(message);
  }
}

export function toApiError(problem: unknown): ApiError {
  const { detail, request_id } = (problem ?? {}) as { detail?: string; request_id?: string };
  return new ApiError(detail ?? "Something went wrong. Please try again.", request_id);
}

/** Unwraps an openapi-fetch result, turning every kind of failure into an ApiError. */
export async function unwrap<T>(call: Promise<{ data?: T; error?: unknown }>): Promise<T> {
  let result;
  try {
    result = await call;
  } catch {
    throw new ApiError("We couldn't reach the server. Check your connection and try again.");
  }
  if (result.data === undefined) throw toApiError(result.error);
  return result.data;
}
