import Link from "next/link";

const REPO_URL = "https://github.com/AndrewNithin21/Nerkaanal-AI-Interviewer";

// Placeholder landing page (Phase 0). The full landing page is task T9.4.
export default function Page() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center gap-8 px-6 py-24">
      <p lang="ta" className="font-tamil text-2xl font-semibold text-turmeric">
        நேர்காணல்
      </p>
      <h1 className="font-display text-5xl leading-tight font-semibold tracking-tight sm:text-6xl">
        Interviews that show their work.
      </h1>
      <p className="max-w-[60ch] text-lg leading-relaxed text-muted-foreground">
        A real-time voice AI interviewer for AI, ML and Data Engineering roles. It adapts to your
        answers, runs a live coding round, and backs every score with evidence.
      </p>
      <div className="flex flex-wrap gap-3">
        {/* /demo lands in Phase 2 (T2.9). */}
        <Link
          href="/demo"
          className="rounded-md bg-primary px-5 py-3 font-medium text-primary-foreground transition-opacity hover:opacity-90"
        >
          Try a 5-min interview
        </Link>
        <a
          href={REPO_URL}
          className="rounded-md border px-5 py-3 font-medium transition-colors hover:bg-accent"
        >
          View on GitHub
        </a>
      </div>
      <p className="text-sm text-muted-foreground">
        Status: in development. Live demo coming soon.
      </p>
    </main>
  );
}
