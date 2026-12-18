"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ActivityPanel } from "@/components/chat/activity-panel";
import { ChatSidebar } from "@/components/chat/chat-sidebar";
import { ChatThread } from "@/components/chat/chat-thread";
import { MessageComposer } from "@/components/chat/message-composer";
import { ChevronDown, Menu } from "@/components/ui/icons";
import type { ChatMessage } from "@/lib/types";
import {
  getChatHistory,
  listChats,
  streamChat,
  type ChatThreadSummary,
} from "@/lib/api";
import {
  clearAuthSession,
  getAccessToken,
  getAuthUser,
  type AuthUser,
} from "@/lib/auth";
import { cn, formatTime } from "@/lib/utils";

export function ChatShell() {
  const router = useRouter();
  const [authChecked, setAuthChecked] = useState(false);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [threads, setThreads] = useState<ChatThreadSummary[]>([]);
  const [activeThreadId, setActiveThreadId] = useState("default");
  const [draft, setDraft] = useState("");
  const [selectedModel, setSelectedModel] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [activityOpen, setActivityOpen] = useState(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setSidebarOpen(false);
        setActivityOpen(false);
      }
    }

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    const token = getAccessToken();
    const storedUser = getAuthUser();
    if (!token || !storedUser) {
      router.replace("/sign-in");
      return;
    }
    setUser(storedUser);
    setAuthChecked(true);

    let cancelled = false;
    listChats().then((items) => {
      if (!cancelled) setThreads(items);
    });
    getChatHistory("default").then((history) => {
      if (cancelled || history.length === 0) return;
      setMessages(
        history.map((item) => ({
          id: crypto.randomUUID(),
          role: item.role === "user" ? "user" : "system",
          content: item.content,
          time: formatTime(),
        })),
      );
    });
    return () => {
      cancelled = true;
    };
  }, [router]);

  function handleSignOut() {
    clearAuthSession();
    router.push("/sign-in");
  }

  if (!authChecked) {
    return null;
  }

  async function handleSend() {
    const content = draft.trim();
    if (!content) return;

    const assistantId = crypto.randomUUID();
    setMessages((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        role: "user",
        content,
        time: formatTime(),
      },
      {
        id: assistantId,
        role: "system",
        content: "",
        time: formatTime(),
        statusText: "Thinking...",
        toolsUsed: [],
        isStreaming: true,
      },
    ]);
    setDraft("");
    inputRef.current?.focus();
    setIsSending(true);

    const updateAssistant = (
      updater: (msg: ChatMessage) => ChatMessage,
    ) => {
      setMessages((current) =>
        current.map((msg) => (msg.id === assistantId ? updater(msg) : msg)),
      );
    };

    try {
      await streamChat(
        content,
        {
          onStatus: (status) => {
            updateAssistant((msg) => ({ ...msg, statusText: status }));
          },
          onToolStart: (tool, status) => {
            updateAssistant((msg) => {
              const existing = msg.toolsUsed ?? [];
              const nextTools = existing.some((t) => t.name === tool)
                ? existing.map((t) =>
                    t.name === tool ? { ...t, status: "running" as const } : t,
                  )
                : [...existing, { name: tool, status: "running" as const }];
              return {
                ...msg,
                statusText: status,
                toolsUsed: nextTools,
              };
            });
          },
          onToolEnd: (tool) => {
            updateAssistant((msg) => ({
              ...msg,
              statusText: "Generating response...",
              toolsUsed: (msg.toolsUsed ?? []).map((t) =>
                t.name === tool ? { ...t, status: "done" as const } : t,
              ),
            }));
          },
          onToken: (token) => {
            updateAssistant((msg) => ({
              ...msg,
              statusText: undefined,
              content: msg.content + token,
            }));
          },
          onDone: () => {
            updateAssistant((msg) => ({
              ...msg,
              statusText: undefined,
              isStreaming: false,
            }));
          },
          onError: (errMsg) => {
            updateAssistant((msg) => ({
              ...msg,
              statusText: undefined,
              isStreaming: false,
              content: msg.content || errMsg,
            }));
          },
        },
        selectedModel || undefined,
        activeThreadId,
      );
    } finally {
      setIsSending(false);
      listChats().then((items) => setThreads(items));
    }
  }

  function handleNewInvestigation() {
    setActiveThreadId(crypto.randomUUID());
    setMessages([]);
    setDraft("");
    setSidebarOpen(false);
    inputRef.current?.focus();
  }

  async function handleSelectThread(threadId: string) {
    setActiveThreadId(threadId);
    setSidebarOpen(false);
    const history = await getChatHistory(threadId);
    setMessages(
      history.map((item) => ({
        id: crypto.randomUUID(),
        role: item.role === "user" ? "user" : "system",
        content: item.content,
        time: formatTime(),
      })),
    );
  }

  return (
    <div className="flex h-dvh overflow-hidden bg-app text-ink">
      <ChatSidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        onNewInvestigation={handleNewInvestigation}
        threads={threads}
        activeThreadId={activeThreadId}
        onSelectThread={handleSelectThread}
        user={user}
        onSignOut={handleSignOut}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 shrink-0 items-center gap-3 border-b border-line bg-app/90 px-4 sm:px-6">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open sidebar"
            aria-expanded={sidebarOpen}
            aria-controls="chat-sidebar"
            className="grid h-9 w-9 place-items-center rounded-md border border-line text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent lg:hidden"
          >
            <Menu className="h-4 w-4" />
          </button>

          <div className="min-w-0">
            <h1 className="truncate text-sm font-semibold text-ink">
              Security Investigation
            </h1>
          </div>

          <div className="ml-auto flex items-center gap-2">
            <button
              type="button"
              onClick={() => setActivityOpen((value) => !value)}
              aria-expanded={activityOpen}
              aria-controls="activity-panel"
              className="inline-flex items-center gap-2 rounded-lg border border-line bg-card px-3 py-2 text-xs font-medium text-muted transition-colors hover:border-accent/40 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              Activity
              <ChevronDown
                className={cn(
                  "h-3.5 w-3.5 transition-transform",
                  activityOpen && "rotate-180",
                )}
              />
            </button>
          </div>
        </header>

        <div className="flex min-h-0 flex-1">
          <main className="flex min-w-0 flex-1 flex-col">
            <ChatThread
              messages={messages}
              onPickPrompt={(prompt) => {
                setDraft(prompt);
                inputRef.current?.focus();
              }}
            />
            <MessageComposer
              value={draft}
              onChange={setDraft}
              onSubmit={handleSend}
              inputRef={inputRef}
              selectedModel={selectedModel}
              onModelChange={setSelectedModel}
              isSending={isSending}
            />
          </main>

          <ActivityPanel
            open={activityOpen}
            onClose={() => setActivityOpen(false)}
          />
        </div>
      </div>
    </div>
  );
}
