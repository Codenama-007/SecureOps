import { ButtonLink } from "@/components/ui/button";
import type { AuthApiResult } from "@/lib/api";
import { cn } from "@/lib/utils";

type AuthStatusProps = {
  result: AuthApiResult;
};

export function AuthStatus({ result }: AuthStatusProps) {
  const success = result.ok;
  const label =
    result.status === 0
      ? "Network error"
      : `HTTP ${result.status} ${result.statusText}`.trim();

  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "space-y-3 rounded-lg border p-3 text-xs leading-5",
        success
          ? "border-accent/30 bg-accent/[0.06] text-muted"
          : "border-red-500/30 bg-red-500/[0.06] text-muted",
      )}
    >
      <p
        className={cn(
          "font-mono text-[11px] font-medium tracking-[0.12em]",
          success ? "text-accent" : "text-red-400",
        )}
      >
        {label}
      </p>
      <p>{result.message}</p>
      {success && (
        <ButtonLink href="/chat" size="sm" className="w-full">
          Continue to chat
        </ButtonLink>
      )}
    </div>
  );
}
