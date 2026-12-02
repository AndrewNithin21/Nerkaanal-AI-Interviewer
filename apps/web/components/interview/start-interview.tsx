"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { api, unwrap, type ApiError } from "@/lib/api/client";

import { ErrorMessage } from "./error-message";

/** Placeholder for the setup wizard (T2.9): one fixed AI Engineer interview in text mode. */
export function StartInterview() {
  const router = useRouter();
  const [consented, setConsented] = useState(false);
  const start = useMutation<string, ApiError>({
    mutationFn: async () => {
      const { id } = await unwrap(
        api.POST("/v1/interviews", {
          body: {
            mode: "practice",
            config: {
              role_family: "ai_engineer",
              seniority: "mid",
              type: "mixed",
              duration_min: 15,
              persona: "mentor",
              language: "en",
              voice_enabled: false,
            },
          },
        }),
      );
      const path = { params: { path: { interview_id: id } } };
      const body = { recording: false, evaluation: true } as const;
      await unwrap(api.POST("/v1/interviews/{interview_id}/consent", { ...path, body }));
      await unwrap(api.POST("/v1/interviews/{interview_id}/start", path));
      return id;
    },
    onSuccess: (id) => router.push(`/interview/${id}`),
  });

  return (
    <div className="flex flex-col gap-6">
      <label className="flex items-start gap-3">
        <input
          type="checkbox"
          checked={consented}
          onChange={(event) => setConsented(event.target.checked)}
          className="mt-1 size-5 accent-primary"
        />
        <span>
          I agree that my written answers are processed by an AI interviewer and evaluated by AI. No
          audio or video is recorded.
        </span>
      </label>
      {start.error && <ErrorMessage error={start.error} />}
      <button
        type="button"
        disabled={!consented || start.isPending || start.isSuccess}
        onClick={() => start.mutate()}
        className="self-start rounded-md bg-primary px-5 py-3 font-medium text-primary-foreground disabled:opacity-50"
      >
        Start interview
      </button>
    </div>
  );
}
