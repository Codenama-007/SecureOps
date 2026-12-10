import { chatPromptSuggestions } from "@/lib/mock/chat";
import type { ChatMessage } from "@/lib/types";
import { cn } from "@/lib/utils";

type ChatThreadProps = {
  messages: ChatMessage[];
  onPickPrompt: (prompt: string) => void;
};

export function ChatThread({ messages, onPickPrompt }: ChatThreadProps) {
  return (
    <div
      className="scrollbar-thin flex-1 overflow-y-auto px-4 py-6 sm:px-6"
      role="log"
      aria-live="polite"
      aria-label="Conversation"
    >
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-4">
        <MessageBubble
          id="greeting"
          role="system"
          time="system"
          content="Oh, hello world!"
        />
        <p className="px-1 text-xs text-muted">
          Demo workspace — the assistant is not connected. Messages stay in this
          browser tab.
        </p>

        {messages.map((message) => (
          <MessageBubble key={message.id} {...message} />
        ))}

        {messages.length === 0 && (
          <div className="mt-2 rounded-xl border border-dashed border-line bg-card/40 p-4">
            <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
              Try a demo prompt
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {chatPromptSuggestions.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => onPickPrompt(prompt)}
                  className="rounded-full border border-line bg-app/60 px-3 py-1.5 text-xs text-muted transition-colors hover:border-accent/40 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function MessageBubble({
  role,
  content,
  time,
  statusText,
  toolsUsed,
  isStreaming,
}: ChatMessage) {
  const isUser = role === "user";

  return (
    <div className={cn("flex", isUser ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[85%] rounded-xl border px-4 py-3",
          isUser ? "border-accent/30 bg-accent/10" : "border-line bg-card",
        )}
      >
        <div className="flex items-center gap-2">
          <span
            className={cn(
              "font-mono text-[10px] uppercase tracking-[0.16em]",
              isUser ? "text-accent" : "text-slate-500",
            )}
          >
            {isUser ? "You" : "SecureOps"}
          </span>
          <span className="font-mono text-[10px] text-slate-600">{time}</span>
        </div>

        {!isUser && toolsUsed && toolsUsed.length > 0 && (
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            <span className="font-mono text-[10px] uppercase tracking-[0.12em] text-slate-500">
              Tools:
            </span>
            {toolsUsed.map((tool) => (
              <span
                key={tool.name}
                className={cn(
                  "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-mono text-[11px]",
                  tool.status === "running"
                    ? "border-accent/40 bg-accent/10 text-accent"
                    : "border-line bg-app/60 text-muted",
                )}
              >
                <span>{tool.status === "running" ? "⟳" : "✓"}</span>
                <span>{tool.name}</span>
              </span>
            ))}
          </div>
        )}

        {!isUser && isStreaming && statusText && (
          <p className="mt-1.5 animate-pulse font-mono text-xs text-accent">
            {statusText}
          </p>
        )}

        {(content || isUser) && (
          <p className="mt-1.5 whitespace-pre-wrap break-words text-sm leading-6 text-ink">
            {content}
          </p>
        )}
      </div>
    </div>
  );
}
