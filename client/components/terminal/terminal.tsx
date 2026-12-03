import type { ReactNode } from "react";
import type {
  TerminalEvent,
  TerminalEventKind,
  TerminalStatus,
} from "@/lib/types";
import { cn } from "@/lib/utils";

type TerminalProps = {
  title: string;
  subtitle?: string;
  status?: TerminalStatus;
  events: TerminalEvent[];
  animate?: boolean;
  className?: string;
  bodyClassName?: string;
  footer?: ReactNode;
};

const statusConfig: Record<
  TerminalStatus,
  { label: string; dot: string; badge: string }
> = {
  idle: { label: "Idle", dot: "bg-slate-500", badge: "border-line text-muted" },
  active: {
    label: "Running",
    dot: "bg-accent",
    badge: "border-accent/30 text-accent",
  },
  success: {
    label: "Complete",
    dot: "bg-accent",
    badge: "border-accent/30 text-accent",
  },
  warn: {
    label: "Attention",
    dot: "bg-amber-400",
    badge: "border-amber-400/30 text-amber-300",
  },
  demo: {
    label: "Simulated",
    dot: "bg-accent",
    badge: "border-accent/30 text-accent",
  },
};

const eventConfig: Record<TerminalEventKind, { prefix: string; tone: string }> = {
  command: { prefix: "$", tone: "text-ink" },
  info: { prefix: ">", tone: "text-slate-400" },
  success: { prefix: "+", tone: "text-accent" },
  warn: { prefix: "!", tone: "text-amber-300" },
  error: { prefix: "x", tone: "text-red-400" },
};

export function Terminal({
  title,
  subtitle,
  status = "demo",
  events,
  animate = false,
  className,
  bodyClassName,
  footer,
}: TerminalProps) {
  const statusDetails = statusConfig[status];

  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-xl border border-line bg-[#070b0f] font-mono text-xs text-slate-300",
        className,
      )}
    >
      <div className="flex items-center gap-3 border-b border-line/80 bg-white/[0.03] px-4 py-3">
        <span
          className={cn("h-2 w-2 shrink-0 rounded-full", statusDetails.dot)}
          aria-hidden="true"
        />
        <div className="min-w-0">
          <p className="truncate text-[11px] font-medium uppercase tracking-[0.16em] text-ink">
            {title}
          </p>
          {subtitle && (
            <p className="truncate text-[10px] text-slate-500">{subtitle}</p>
          )}
        </div>
        <span
          className={cn(
            "ml-auto shrink-0 rounded-full border px-2 py-0.5 text-[9px] uppercase tracking-[0.14em]",
            statusDetails.badge,
          )}
        >
          {statusDetails.label}
        </span>
      </div>

      <div className={cn("relative px-4 py-4", bodyClassName)}>
        <div
          className="terminal-scanlines pointer-events-none absolute inset-0"
          aria-hidden="true"
        />
        <span
          className="pointer-events-none absolute left-0 top-0 h-3 w-3 border-l border-t border-accent/30"
          aria-hidden="true"
        />
        <span
          className="pointer-events-none absolute bottom-0 right-0 h-3 w-3 border-b border-r border-accent/30"
          aria-hidden="true"
        />

        <ol className="relative space-y-1.5" aria-label={`${title} log`}>
          {events.map((event, index) => {
            const details = eventConfig[event.kind];

            return (
              <li
                key={event.id}
                className="terminal-line flex gap-3"
                data-animate={animate ? "true" : "false"}
                style={
                  animate
                    ? { animationDelay: `${index * 120}ms` }
                    : undefined
                }
              >
                {event.time && (
                  <span className="w-12 shrink-0 text-right text-[10px] leading-5 text-slate-600">
                    {event.time}
                  </span>
                )}
                <span
                  className={cn("shrink-0 leading-5", details.tone)}
                  aria-hidden="true"
                >
                  {details.prefix}
                </span>
                <span
                  className={cn(
                    "min-w-0 whitespace-pre-wrap break-words leading-5",
                    event.kind === "info"
                      ? "text-slate-400"
                      : details.tone,
                  )}
                >
                  {event.text}
                </span>
              </li>
            );
          })}
        </ol>

        <span
          className="terminal-cursor relative mt-2 inline-block h-3.5 w-1.5 bg-accent/80"
          aria-hidden="true"
        />
      </div>

      {footer && (
        <div className="relative border-t border-line/80 bg-white/[0.02] px-4 py-2.5 text-[10px] leading-4 text-slate-500">
          {footer}
        </div>
      )}
    </div>
  );
}
