import { StartInterview } from "@/components/interview/start-interview";

export default function NewInterviewPage() {
  return (
    <>
      <h1 className="font-display text-3xl font-semibold">AI Engineer practice interview</h1>
      <p className="max-w-[60ch] text-muted-foreground">
        A 15-minute text interview: a short introduction, technical and behavioral questions, then
        time for your own questions.
      </p>
      <StartInterview />
    </>
  );
}
