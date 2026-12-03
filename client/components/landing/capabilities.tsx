import type { ComponentType, SVGProps } from "react";
import {
  CheckCircle,
  FileText,
  History,
  Layers,
  Search,
  Shield,
} from "@/components/ui/icons";
import type { CapabilityIcon } from "@/lib/mock/landing";
import { capabilities } from "@/lib/mock/landing";

const iconMap: Record<
  CapabilityIcon,
  ComponentType<SVGProps<SVGSVGElement>>
> = {
  search: Search,
  history: History,
  report: FileText,
  shield: Shield,
  layers: Layers,
  check: CheckCircle,
};

export function Capabilities() {
  return (
    <section
      id="platform"
      className="scroll-mt-20 border-b border-slate-200/70 bg-white"
    >
      <div className="mx-auto w-full max-w-7xl px-5 py-16 sm:px-8 lg:py-20">
        <div className="max-w-2xl">
          <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-accent-strong">
            Platform
          </p>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight text-landing-ink sm:text-4xl">
            Built for the investigation, not just the alert.
          </h2>
          <p className="mt-3 text-base leading-7 text-landing-muted">
            Every capability is designed around one outcome: helping a security
            team understand what matters and explain it clearly.
          </p>
        </div>

        <ul className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {capabilities.map((capability) => {
            const Icon = iconMap[capability.icon];

            return (
              <li
                key={capability.title}
                className="rounded-xl border border-slate-200 bg-landing/60 p-5 transition-colors hover:border-accent/40 hover:bg-white"
              >
                <span className="grid h-10 w-10 place-items-center rounded-lg border border-accent/20 bg-accent/[0.07] text-accent-strong">
                  <Icon className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-sm font-semibold text-landing-ink">
                  {capability.title}
                </h3>
                <p className="mt-2 text-sm leading-6 text-landing-muted">
                  {capability.description}
                </p>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
