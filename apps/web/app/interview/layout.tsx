import { Providers } from "@/components/providers";

export default function InterviewLayout({ children }: LayoutProps<"/interview">) {
  return (
    <Providers>
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 px-6 py-8">
        {children}
      </main>
    </Providers>
  );
}
