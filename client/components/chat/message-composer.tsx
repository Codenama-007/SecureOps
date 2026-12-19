"use client";

import { useEffect, type KeyboardEvent, type RefObject } from "react";
import { Send } from "@/components/ui/icons";

const AVAILABLE_MODELS = [
  { id: "openai/gpt-oss-120b", label: "GPT-OSS 120B (Groq)" },
  { id: "qwen/qwen3.8-27b", label: "Qwen 3.8 27B (Groq)" },
  { id: "gemini-4-hydrogen", label: "Gemini 4 Hydrogen" },
] as const;

type MessageComposerProps = {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  selectedModel?: string;
  onModelChange?: (model: string) => void;
  isSending?: boolean;
};

export function MessageComposer({
  value,
  onChange,
  onSubmit,
  inputRef,
  selectedModel = "",
  onModelChange,
  isSending = false,
}: MessageComposerProps) {
  useEffect(() => {
    if (!selectedModel && onModelChange) {
      onModelChange(AVAILABLE_MODELS[0].id);
    }
  }, [onModelChange, selectedModel]);

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();
      if (!isSending) {
        onSubmit();
      }
    }
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (!isSending) {
          onSubmit();
        }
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
        <div className="flex shrink-0 items-center gap-1.5">
          <select
            aria-label="LLM model"
            value={selectedModel || AVAILABLE_MODELS[0].id}
            onChange={(event) => onModelChange?.(event.target.value)}
            title="Select an LLM model"
            className="h-10 max-w-[180px] truncate rounded-lg border border-line bg-app px-2 text-xs text-ink focus:border-accent/50 focus:outline-none"
          >
            {AVAILABLE_MODELS.map((model) => (
              <option key={model.id} value={model.id}>
                {model.label}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={!value.trim() || isSending}
            aria-label="Send message"
            className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-accent text-[#052e16] transition-colors hover:bg-accent-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-transparent disabled:pointer-events-none disabled:opacity-40"
          >
            <Send className="h-4 w-4" />
          </button>
        </div>
      </div>
      <p className="mx-auto mt-2 w-full max-w-3xl text-[11px] text-slate-500">
        Enter to send · Shift + Enter for a new line
      </p>
    </form>
  );
}
