import { workflowSteps } from "@/lib/mock/landing";

export function Workflow() {
  return (
    <section id="how-it-works" className="scroll-mt-20 bg-landing">
      <div className="mx-auto w-full max-w-7xl px-5 py-16 sm:px-8 lg:py-20">
        <div className="max-w-2xl">
          <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-accent-strong">
            How it works
          </p>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight text-landing-ink sm:text-4xl">
            From question to evidence to report.
          </h2>
          <p className="mt-3 text-base leading-7 text-landing-muted">
            A simple workflow keeps the investigation focused and the output
            easy to review.
          </p>
        </div>

        <ol className="mt-10 grid gap-4 lg:grid-cols-3">
          {workflowSteps.map((step) => (
            <li
              key={step.step}
              className="rounded-xl border border-slate-200 bg-white p-6"
            >
              <span className="font-mono text-xs text-accent-strong">
                {step.step}
              </span>
              <h3 className="mt-3 text-base font-semibold text-landing-ink">
                {step.title}
              </h3>
              <p className="mt-2 text-sm leading-6 text-landing-muted">
                {step.description}
              </p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
