"use client";

import type { KeyboardEvent, RefObject } from "react";
import { Send } from "@/components/ui/icons";

type MessageComposerProps = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  inputRef: RefObject<HTMLTextAreaElement | null>;
};

export function MessageComposer({
  value,
  onChange,
  onSubmit,
  inputRef,
}: MessageComposerProps) {
  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();
      onSubmit();
    }
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      className="border-t border-line bg-app/80 px-4 py-3 sm:px-6"
    >
      <div className="mx-auto flex w-full max-w-3xl items-end gap-2 rounded-xl border border-line bg-card p-2 transition-colors focus-within:border-accent/50">
        <textarea
          ref={inputRef}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          rows={2}
          maxLength={4000}
          placeholder="Describe the application or investigation you want to start…"
          aria-label="Message"
          className="max-h-40 min-h-[44px] flex-1 resize-none bg-transparent px-2 py-1.5 text-sm leading-6 text-ink placeholder:text-slate-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={!value.trim()}
          aria-label="Send message"
          className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-accent text-[#052e16] transition-colors hover:bg-accent-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-transparent disabled:pointer-events-none disabled:opacity-40"
        >
          <Send className="h-4 w-4" />
        </button>
      </div>
      <p className="mx-auto mt-2 w-full max-w-3xl text-[11px] text-slate-500">
        Enter to send · Shift + Enter for a new line · Local demo only
      </p>
    </form>
  );
}
