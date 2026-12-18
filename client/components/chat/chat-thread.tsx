"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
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
          Start a security investigation by entering a target URL or scan
          request below.
        </p>

        {messages.map((message) => (
          <MessageBubble key={message.id} {...message} />
        ))}

        {messages.length === 0 && (
          <div className="mt-2 rounded-xl border border-dashed border-line bg-card/40 p-4">
            <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-slate-500">
              Suggested prompts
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

function hasVulnerabilities(content: string): boolean {
  const trimmed = content.trim();
  if (!trimmed) return false;
  const noVulnPattern =
    /\b(no vulnerabilities|0 vulnerabilities|no security vulnerabilities|no issues found|none found)\b/i;
  return !noVulnPattern.test(trimmed);
}

function CopyAgentPromptButton({ content }: { content: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    const prompt = `hey agent i have seen these vulnerabilities for my website please fix it these vulnerabilities\n\n${content}`;
    try {
      await navigator.clipboard.writeText(prompt);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard write may fail in restricted contexts
    }
  };

  return (
    <div className="mt-2 flex justify-end">
      <button
        type="button"
        onClick={handleCopy}
        title="copy as prompt for your coding agent"
        aria-label="copy as prompt for your coding agent"
        className="inline-flex items-center gap-1.5 rounded-md border border-line bg-app/60 px-2 py-1 text-[11px] text-muted transition-colors hover:border-accent/40 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        {copied ? (
          <svg
            xmlns="http://www.w3.org/2000/svg"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-3.5 w-3.5 text-accent"
            aria-hidden="true"
          >
            <polyline points="20 6 9 17 4 12" />
          </svg>
        ) : (
          <svg
            xmlns="http://www.w3.org/2000/svg"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
            className="h-3.5 w-3.5"
            aria-hidden="true"
          >
            <rect width="14" height="14" x="8" y="8" rx="2" ry="2" />
            <path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2" />
          </svg>
        )}
      </button>
    </div>
  );
}

function MessageBubble({
  id,
  role,
  content,
  time,
  statusText,
  toolsUsed,
  isStreaming,
}: ChatMessage) {
  const isUser = role === "user";
  const showCopyPrompt =
    !isUser &&
    id !== "greeting" &&
    !isStreaming &&
    hasVulnerabilities(content);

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

        {(content || isUser) &&
          (isUser ? (
            <p className="mt-1.5 whitespace-pre-wrap break-words text-sm leading-6 text-ink">
              {content}
            </p>
          ) : (
            <div className="mt-1.5 break-words text-sm leading-6 text-ink">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  p: ({ children }) => (
                    <p className="mb-2 last:mb-0">{children}</p>
                  ),
                  h1: ({ children }) => (
                    <h1 className="mb-2 mt-3 text-base font-semibold text-ink first:mt-0">
                      {children}
                    </h1>
                  ),
                  h2: ({ children }) => (
                    <h2 className="mb-2 mt-3 text-sm font-semibold text-ink first:mt-0">
                      {children}
                    </h2>
                  ),
                  h3: ({ children }) => (
                    <h3 className="mb-1.5 mt-2.5 text-sm font-medium text-ink first:mt-0">
                      {children}
                    </h3>
                  ),
                  ul: ({ children }) => (
                    <ul className="mb-2 list-disc space-y-1 pl-5 last:mb-0">
                      {children}
                    </ul>
                  ),
                  ol: ({ children }) => (
                    <ol className="mb-2 list-decimal space-y-1 pl-5 last:mb-0">
                      {children}
                    </ol>
                  ),
                  li: ({ children }) => (
                    <li className="leading-6">{children}</li>
                  ),
                  a: ({ href, children }) => (
                    <a
                      href={href}
                      target="_blank"
                      rel="noreferrer"
                      className="text-accent underline underline-offset-2 hover:opacity-80"
                    >
                      {children}
                    </a>
                  ),
                  blockquote: ({ children }) => (
                    <blockquote className="my-2 border-l-2 border-accent/50 pl-3 text-muted">
                      {children}
                    </blockquote>
                  ),
                  code: ({ className, children }) => {
                    const isBlock = Boolean(className);
                    if (isBlock) {
                      return (
                        <code className={cn("font-mono text-xs", className)}>
                          {children}
                        </code>
                      );
                    }
                    return (
                      <code className="rounded bg-app/80 px-1.5 py-0.5 font-mono text-xs text-accent">
                        {children}
                      </code>
                    );
                  },
                  pre: ({ children }) => (
                    <pre className="my-2 overflow-x-auto rounded-lg border border-line bg-app/80 p-3 font-mono text-xs leading-5 text-ink">
                      {children}
                    </pre>
                  ),
                  table: ({ children }) => (
                    <div className="my-2 overflow-x-auto">
                      <table className="w-full border-collapse border border-line text-xs">
                        {children}
                      </table>
                    </div>
                  ),
                  th: ({ children }) => (
                    <th className="border border-line bg-app/80 px-2.5 py-1.5 text-left font-medium text-ink">
                      {children}
                    </th>
                  ),
                  td: ({ children }) => (
                    <td className="border border-line px-2.5 py-1.5 text-muted">
                      {children}
                    </td>
                  ),
                  hr: () => <hr className="my-3 border-line" />,
                }}
              >
                {content}
              </ReactMarkdown>
            </div>
          ))}

        {showCopyPrompt && <CopyAgentPromptButton content={content} />}
      </div>
    </div>
  );
}
