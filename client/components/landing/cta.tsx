import { ButtonLink } from "@/components/ui/button";

export function Cta() {
  return (
    <section className="bg-landing px-5 pb-16 sm:px-8 lg:pb-20">
      <div className="relative mx-auto max-w-7xl overflow-hidden rounded-2xl border border-line bg-app px-6 py-12 sm:px-10 lg:px-14">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_80%_0%,rgba(34,197,94,0.18),transparent_50%)]" />

        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-accent">
              Get started
            </p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight text-ink sm:text-4xl">
              Explore the workspace with simulated data.
            </h2>
            <p className="mt-3 text-sm leading-6 text-muted">
              No real account or live scan required. A local demo API validates
              the sign-in and registration forms.
            </p>
          </div>

          <div className="flex flex-col gap-3 sm:flex-row lg:shrink-0">
            <ButtonLink href="/sign-up" size="lg">
              Create account
            </ButtonLink>
            <ButtonLink href="/chat" variant="secondary" size="lg">
              Open demo workspace
            </ButtonLink>
          </div>
        </div>
      </div>
    </section>
  );
}
