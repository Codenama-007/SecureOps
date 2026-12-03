import { cn } from "@/lib/utils";

type LogoProps = {
  tone?: "on-light" | "on-dark";
  showWordmark?: boolean;
  className?: string;
};

export function Logo({
  tone = "on-light",
  showWordmark = true,
  className,
}: LogoProps) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <span
        className="grid h-8 w-8 place-items-center rounded-lg border border-accent/40 bg-accent/10 font-mono text-sm font-bold text-accent"
        aria-hidden="true"
      >
        &gt;_
      </span>
      {showWordmark && (
        <span
          className={cn(
            "text-sm font-semibold tracking-tight",
            tone === "on-dark" ? "text-ink" : "text-landing-ink",
          )}
        >
          SecureOps
        </span>
      )}
    </span>
  );
}
