import type { Interview, Stage } from "@/lib/api/client";
import { cn } from "@/lib/utils";

const LABELS: Record<Stage, string> = {
  intro: "Intro",
  resume_deep_dive: "Résumé",
  technical: "Technical",
  coding: "Coding",
  system_design: "System design",
  behavioral: "Behavioral",
  candidate_questions: "Your questions",
  wrap_up: "Wrap-up",
};

export function StageProgress({ interview }: { interview: Interview }) {
  return (
    <ol aria-label="Interview stages" className="flex flex-wrap gap-2 text-sm">
      {interview.plan?.stages.map(({ stage }) => {
        const current = stage === interview.current_stage;
        return (
          <li
            key={stage}
            aria-current={current ? "step" : undefined}
            className={cn(
              "rounded-full border px-3 py-1 text-muted-foreground",
              current && "border-primary font-semibold text-foreground",
            )}
          >
            <span>{LABELS[stage]}</span>
          </li>
        );
      })}
    </ol>
  );
}
