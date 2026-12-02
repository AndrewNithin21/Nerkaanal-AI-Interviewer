import { Suspense } from "react";

import { InterviewRoom } from "@/components/interview/interview-room";

export default function InterviewPage({ params }: PageProps<"/interview/[id]">) {
  return (
    <>
      <h1 className="sr-only">Interview</h1>
      <Suspense fallback={<p>Loading interview…</p>}>
        {params.then(({ id }) => (
          <InterviewRoom id={id} />
        ))}
      </Suspense>
    </>
  );
}
