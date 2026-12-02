import type { ApiError } from "@/lib/api/client";

export function ErrorMessage({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-md border border-destructive px-4 py-3 text-sm">
      {error.message}
      {error.requestId && (
        <span className="block font-mono text-xs text-muted-foreground">
          Request ID: {error.requestId}
        </span>
      )}
      {onRetry && (
        <button type="button" onClick={onRetry} className="ml-3 underline underline-offset-4">
          Try again
        </button>
      )}
    </div>
  );
}
