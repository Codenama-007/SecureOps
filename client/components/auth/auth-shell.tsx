import Link from "next/link";
import type { ReactNode } from "react";
import { Terminal } from "@/components/terminal/terminal";
import { Logo } from "@/components/ui/logo";
import type { TerminalEvent } from "@/lib/types";

type AuthShellProps = {
  children: ReactNode;
  footer: ReactNode;
  title: string;
  description: string;
  events: TerminalEvent[];
};

export function AuthShell({
  children,
  footer,
  title,
  description,
  events,
}: AuthShellProps) {
  return (
    <div className="relative flex min-h-dvh flex-col overflow-hidden bg-app text-ink">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_20%_0%,rgba(34,197,94,0.12),transparent_45%)]" />

      <header className="relative z-10 border-b border-line/70">
        <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-5 sm:px-8">
          <Link
            href="/"
            aria-label="SecureOps home"
            className="rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-transparent"
          >
            <Logo tone="on-dark" />
          </Link>
          <span className="rounded-full border border-line bg-card px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
            Demo build
          </span>
        </div>
      </header>

      <main className="relative z-10 mx-auto grid w-full max-w-6xl flex-1 items-center gap-12 px-5 py-10 sm:px-8 lg:grid-cols-[1.05fr_0.95fr] lg:py-16">
        <section className="hidden flex-col lg:flex">
          <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-accent">
            SecureOps workspace
          </p>
          <h1 className="mt-4 max-w-md text-4xl font-semibold tracking-tight text-ink">
            Investigate with context, not noise.
          </h1>
          <p className="mt-4 max-w-md text-sm leading-6 text-muted">
            Bring recon, evidence and reporting into one investigation timeline.
            Auth requests are validated by a local demo API.
          </p>

          <Terminal
            className="mt-8"
            title="session.status"
            subtitle="Simulated authentication state"
            status="demo"
            events={events}
            animate
          />

          <p className="mt-4 font-mono text-[11px] text-slate-500">
            Credentials are sent to the local demo API for validation only and
            are never stored.
          </p>
        </section>

        <section className="mx-auto w-full max-w-md">
          <div className="rounded-2xl border border-line bg-card/80 p-6 shadow-2xl shadow-black/40 backdrop-blur sm:p-8">
            <h2 className="text-xl font-semibold tracking-tight text-ink">
              {title}
            </h2>
            <p className="mt-1.5 text-sm leading-6 text-muted">{description}</p>
            <div className="mt-6">{children}</div>
          </div>

          <div className="mt-5 text-center text-xs text-muted">{footer}</div>
        </section>
      </main>
    </div>
  );
}
