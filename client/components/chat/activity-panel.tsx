import { Terminal } from "@/components/terminal/terminal";
import { X } from "@/components/ui/icons";
import { activityTerminalEvents } from "@/lib/mock/terminal";
import { cn } from "@/lib/utils";

type ActivityPanelProps = {
  open: boolean;
  onClose: () => void;
};

export function ActivityPanel({ open, onClose }: ActivityPanelProps) {
  return (
    <>
      {open && (
        <button
          type="button"
          aria-label="Close activity panel"
          onClick={onClose}
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
        />
      )}

      <aside
        id="activity-panel"
        className={cn(
          "fixed inset-y-0 right-0 z-50 w-full max-w-sm flex-col border-l border-line bg-sidebar lg:static lg:z-auto lg:w-80 lg:max-w-none xl:w-96",
          open ? "flex" : "hidden",
        )}
      >
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-line px-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-ink">
              Activity
            </p>
            <p className="font-mono text-[10px] text-slate-500">
              Simulated investigation stream
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close activity panel"
            className="grid h-9 w-9 place-items-center rounded-md text-muted transition-colors hover:bg-white/5 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="scrollbar-thin flex-1 overflow-y-auto p-4">
          <Terminal
            title="investigation.log"
            subtitle="Frontend demo"
            status="demo"
            events={activityTerminalEvents}
            animate
          />
          <p className="mt-3 text-[11px] leading-5 text-slate-500">
            Illustrative events only. No agent runtime or live scan is
            connected.
          </p>
        </div>
      </aside>
    </>
  );
}
