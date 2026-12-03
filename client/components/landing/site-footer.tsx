import Link from "next/link";
import { Logo } from "@/components/ui/logo";

const groups = [
  {
    title: "Platform",
    links: [
      { label: "Capabilities", href: "#platform" },
      { label: "How it works", href: "#how-it-works" },
    ],
  },
  {
    title: "Workspace",
    links: [
      { label: "Sign in", href: "/sign-in" },
      { label: "Create account", href: "/sign-up" },
      { label: "Demo workspace", href: "/chat" },
    ],
  },
];

export function SiteFooter() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto grid w-full max-w-7xl gap-10 px-5 py-12 sm:px-8 lg:grid-cols-[1.4fr_1fr_1fr]">
        <div>
          <Logo tone="on-light" />
          <p className="mt-4 max-w-xs text-sm leading-6 text-landing-muted">
            An investigation workspace for application security teams. This
            build is a local demo preview.
          </p>
          <p className="mt-4 font-mono text-[11px] text-slate-500">
            No live scans · No accounts · Simulated data only
          </p>
        </div>

        {groups.map((group) => (
          <div key={group.title}>
            <h2 className="text-xs font-semibold uppercase tracking-wide text-landing-ink">
              {group.title}
            </h2>
            <ul className="mt-3 space-y-2">
              {group.links.map((link) => (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    className="text-sm text-landing-muted transition-colors hover:text-landing-ink"
                  >
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="border-t border-slate-200">
        <div className="mx-auto flex w-full max-w-7xl flex-col gap-2 px-5 py-5 text-xs text-slate-500 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <p>© SecureOps. Frontend demo.</p>
          <p>No real authentication, sessions, or scanning is connected.</p>
        </div>
      </div>
    </footer>
  );
}
