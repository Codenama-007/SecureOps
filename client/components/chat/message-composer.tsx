"use client";

import { useCallback, useEffect, useState, type KeyboardEvent, type RefObject } from "react";
import { Send } from "@/components/ui/icons";
import { fetchOllamaModels } from "@/lib/api";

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
  const [models, setModels] = useState<string[]>([]);
  const [loadingModels, setLoadingModels] = useState(true);
  const [modelError, setModelError] = useState<string | null>(null);

  const loadModels = useCallback(async () => {
    setLoadingModels(true);
    setModelError(null);
    const result = await fetchOllamaModels();
    if (!result.ok) {
      setModels([]);
      setModelError(result.error ?? "Ollama unavailable");
    } else {
      setModels(result.models);
      if (result.models.length > 0 && !selectedModel && onModelChange) {
        onModelChange(result.models[0]);
      }
    }
    setLoadingModels(false);
  }, [onModelChange, selectedModel]);

  useEffect(() => {
    void loadModels();
  }, [loadModels]);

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
          <div className="flex items-center gap-1">
            <select
              aria-label="Local Ollama model"
              value={selectedModel}
              onChange={(event) => onModelChange?.(event.target.value)}
              disabled={loadingModels || models.length === 0}
              title={modelError ?? "Select a local Ollama model"}
              className="h-10 max-w-[150px] truncate rounded-lg border border-line bg-app px-2 text-xs text-ink focus:border-accent/50 focus:outline-none disabled:opacity-50"
            >
              {loadingModels ? (
                <option value="">Loading models…</option>
              ) : modelError ? (
                <option value="">Ollama offline</option>
              ) : models.length === 0 ? (
                <option value="">No models</option>
              ) : (
                models.map((model) => (
                  <option key={model} value={model}>
                    {model}
                  </option>
                ))
              )}
            </select>
            <button
              type="button"
              onClick={() => void loadModels()}
              disabled={loadingModels}
              aria-label="Refresh Ollama models"
              title="Refresh local Ollama models"
              className="grid h-10 w-8 place-items-center rounded-lg border border-line bg-app text-xs text-muted transition-colors hover:border-accent/40 hover:text-ink disabled:opacity-40"
            >
              ↻
            </button>
          </div>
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
        Enter to send · Shift + Enter for a new line · Local Ollama
        {modelError ? ` · ${modelError}` : ""}
      </p>
    </form>
  );
}
