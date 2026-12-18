"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";
import { FileText, History, Plus, Settings, X } from "@/components/ui/icons";
import { Logo } from "@/components/ui/logo";
import type { ChatThreadSummary } from "@/lib/api";
import type { AuthUser } from "@/lib/auth";
import { cn } from "@/lib/utils";

type ChatSidebarProps = {
  open: boolean;
  onClose: () => void;
  onNewInvestigation: () => void;
  threads: ChatThreadSummary[];
  activeThreadId: string;
  onSelectThread: (threadId: string) => void;
  user: AuthUser | null;
  onSignOut: () => void;
};

function getInitials(name?: string): string {
  if (!name) return "?";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

const navItems = [
  { label: "Reports", icon: FileText },
  { label: "Settings", icon: Settings },
];

export function ChatSidebar({
  open,
  onClose,
  onNewInvestigation,
  threads,
  activeThreadId,
  onSelectThread,
  user,
  onSignOut,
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
          aria-label="Investigation history"
        >
          <p className="px-3 pb-1 pt-2 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
            Investigation History
          </p>
          {threads.length === 0 ? (
            <p className="px-3 py-2 text-xs text-slate-500">
              No investigations yet.
            </p>
          ) : (
            threads.map((thread) => {
              const isActive = thread.thread_id === activeThreadId;
              return (
                <button
                  key={thread.thread_id}
                  type="button"
                  onClick={() => onSelectThread(thread.thread_id)}
                  className={cn(
                    "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm transition-colors",
                    isActive
                      ? "bg-accent/15 text-ink"
                      : "text-muted hover:bg-white/5 hover:text-ink",
                  )}
                >
                  <History className="h-4 w-4 shrink-0 text-slate-400" />
                  <span className="truncate">
                    {thread.last_message || "New investigation"}
                  </span>
                </button>
              );
            })
          )}

          <p className="px-3 pb-1 pt-4 font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
            Workspace
          </p>
          {navItems.map((item) => {
            const Icon = item.icon;

            return (
              <div
                key={item.label}
                aria-disabled="true"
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
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full border border-accent/30 bg-accent/10 font-mono text-xs font-semibold text-accent">
              {getInitials(user?.full_name)}
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-ink">
                {user?.full_name ?? "Signed-in user"}
              </p>
              <p className="truncate text-[11px] text-slate-500">
                {user?.email ?? ""}
              </p>
            </div>
            <button
              type="button"
              onClick={onSignOut}
              className="rounded-md border border-line px-2 py-1 text-xs text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              Sign out
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
