"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";
import { FileText, History, Plus, Settings, X } from "@/components/ui/icons";
import { Logo } from "@/components/ui/logo";
import { cn } from "@/lib/utils";

type ChatSidebarProps = {
  open: boolean;
  onClose: () => void;
  onNewInvestigation: () => void;
};

const navItems = [
  { label: "Investigation History", icon: History },
  { label: "Reports", icon: FileText },
  { label: "Settings", icon: Settings },
];

export function ChatSidebar({
  open,
  onClose,
  onNewInvestigation,
}: ChatSidebarProps) {
  return (
    <>
      {open && (
        <button
          type="button"
          aria-label="Close sidebar"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
        />
      )}

      <aside
        id="chat-sidebar"
        className={cn(
          "fixed inset-y-0 left-0 z-50 w-72 flex-col border-r border-line bg-sidebar lg:static lg:z-auto lg:flex",
          open ? "flex" : "hidden",
        )}
      >
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-line px-4">
          <Link
            href="/"
            aria-label="SecureOps home"
            className="rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <Logo tone="on-dark" />
          </Link>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close sidebar"
            className="grid h-9 w-9 place-items-center rounded-md text-muted transition-colors hover:bg-white/5 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-3">
          <Button onClick={onNewInvestigation} className="w-full">
            <Plus className="h-4 w-4" />
            New investigation
          </Button>
        </div>

        <nav
          className="scrollbar-thin flex-1 space-y-1 overflow-y-auto px-2"
          aria-label="Workspace"
        >
          <p className="px-3 pb-1 pt-2 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
            Workspace
          </p>
          {navItems.map((item) => {
            const Icon = item.icon;

            return (
              <div
                key={item.label}
                aria-disabled="true"
                title="Not available in this demo"
                className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted/70"
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
                <span className="ml-auto rounded-full border border-line px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-wide text-slate-500">
                  Soon
                </span>
              </div>
            );
          })}
        </nav>

        <div className="border-t border-line p-3">
          <div className="flex items-center gap-3 rounded-lg px-2 py-2">
            <span className="grid h-9 w-9 place-items-center rounded-full border border-accent/30 bg-accent/10 font-mono text-xs font-semibold text-accent">
              DA
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-ink">
                Demo Analyst
              </p>
              <p className="truncate text-[11px] text-slate-500">
                Frontend preview
              </p>
            </div>
          </div>
          <p className="mt-2 px-2 font-mono text-[10px] leading-4 text-slate-600">
            No auth · local session only
          </p>
        </div>
      </aside>
    </>
  );
}
