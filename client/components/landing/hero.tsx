import { Terminal } from "@/components/terminal/terminal";
import { ButtonLink } from "@/components/ui/button";
import { ArrowRight, CheckCircle } from "@/components/ui/icons";
import { landingTerminalEvents } from "@/lib/mock/terminal";

export function Hero() {
  return (
    <section className="relative overflow-hidden border-b border-slate-200/70">
      <div className="landing-grid pointer-events-none absolute inset-0 opacity-70" />
      <div className="pointer-events-none absolute -left-32 top-0 h-96 w-96 rounded-full bg-accent/10 blur-3xl" />

      <div className="relative mx-auto grid w-full max-w-7xl items-center gap-12 px-5 py-16 sm:px-8 lg:grid-cols-[1.05fr_0.95fr] lg:py-24">
        <div>
          <p className="inline-flex items-center gap-2 rounded-full border border-accent/25 bg-accent/[0.07] px-3 py-1 font-mono text-[11px] uppercase tracking-[0.18em] text-accent-strong">
            <span className="h-1.5 w-1.5 rounded-full bg-accent" />
            Application security investigation
          </p>

          <h1 className="mt-5 max-w-2xl text-4xl font-semibold leading-[1.08] tracking-tight text-landing-ink sm:text-5xl lg:text-6xl">
            Investigate application security with an operations-grade workspace.
          </h1>

          <p className="mt-5 max-w-xl text-base leading-7 text-landing-muted sm:text-lg">
            SecureOps brings context, evidence, and reporting into one
            investigation timeline — so your team can move from signal to a
            clear decision without losing the trail.
          </p>

          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <ButtonLink href="/sign-up" size="lg">
              Get started <ArrowRight className="h-4 w-4" />
            </ButtonLink>
            <ButtonLink href="#platform" variant="outline-light" size="lg">
              Explore platform
            </ButtonLink>
          </div>

          <ul className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-landing-muted">
            <li className="inline-flex items-center gap-1.5">
              <CheckCircle className="h-4 w-4 text-accent-strong" />
              Frontend preview
            </li>
            <li className="inline-flex items-center gap-1.5">
              <CheckCircle className="h-4 w-4 text-accent-strong" />
              Simulated data
            </li>
            <li className="inline-flex items-center gap-1.5">
              <CheckCircle className="h-4 w-4 text-accent-strong" />
              No live scanning
            </li>
          </ul>
        </div>

        <div className="lg:pl-4">
          <Terminal
            title="secureops — investigation"
            subtitle="Simulated product demo"
            status="demo"
            events={landingTerminalEvents}
            animate
            className="shadow-2xl shadow-slate-900/10"
            footer="Demo output only. No scan or agent is connected; auth forms use a local demo API."
          />
        </div>
      </div>
    </section>
  );
}
