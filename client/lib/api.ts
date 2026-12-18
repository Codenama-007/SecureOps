import { authHeaders, type AuthUser } from "@/lib/auth";

export const API_BASE_URL = (process.env.NEXT_PUBLIC_URL ?? "").replace(
  /\/+$/,
  "",
);

export const OLLAMA_BASE_URL = (
  process.env.NEXT_PUBLIC_OLLAMA_URL ?? "http://localhost:11434"
).replace(/\/+$/, "");

export type ApiFieldErrors = Record<string, string>;

export type AuthApiResult = {
  ok: boolean;
  status: number;
  statusText: string;
  message: string;
  fieldErrors: ApiFieldErrors;
  accessToken?: string;
  user?: AuthUser;
};

const STATUS_TEXT: Record<number, string> = {
  200: "OK",
  201: "Created",
  400: "Bad Request",
  401: "Unauthorized",
  403: "Forbidden",
  404: "Not Found",
  422: "Unprocessable Entity",
  500: "Internal Server Error",
};

function getStatusText(status: number, fallback: string): string {
  return STATUS_TEXT[status] ?? fallback;
}

function extractDetailMessage(detail: unknown): string | undefined {
  if (!Array.isArray(detail)) return undefined;

  for (const item of detail) {
    if (
      item &&
      typeof item === "object" &&
      typeof (item as { msg?: unknown }).msg === "string"
    ) {
      return (item as { msg: string }).msg;
    }
  }

  return undefined;
}

function extractFieldErrors(detail: unknown): ApiFieldErrors {
  if (!Array.isArray(detail)) return {};

  const errors: ApiFieldErrors = {};

  for (const item of detail) {
    if (!item || typeof item !== "object") continue;

    const record = item as { loc?: unknown; msg?: unknown };
    if (typeof record.msg !== "string" || !Array.isArray(record.loc)) continue;

    const field = record.loc[1];
    if (typeof field === "string" && !(field in errors)) {
      errors[field] = record.msg;
    }
  }

  return errors;
}

function extractMessage(data: unknown, status: number): string {
  if (data && typeof data === "object") {
    const record = data as { message?: unknown; detail?: unknown };

    if (typeof record.message === "string") return record.message;
    if (typeof record.detail === "string") return record.detail;

    const detailMessage = extractDetailMessage(record.detail);
    if (detailMessage) return detailMessage;
  }

  return status >= 200 && status < 300
    ? "Request completed."
    : "The request could not be completed.";
}

export async function postAuth(
  path: string,
  payload: unknown,
): Promise<AuthApiResult> {
  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      credentials: "omit",
    });

    const data: unknown = await response.json().catch(() => null);
    const detail =
      data && typeof data === "object"
        ? (data as { detail?: unknown }).detail
        : undefined;

    const accessToken =
      data && typeof data === "object"
        ? (data as { access_token?: unknown }).access_token
        : undefined;
    const user =
      data && typeof data === "object"
        ? (data as { user?: unknown }).user
        : undefined;

    return {
      ok: response.ok,
      status: response.status,
      statusText: getStatusText(response.status, response.statusText),
      message: extractMessage(data, response.status),
      fieldErrors: extractFieldErrors(detail),
      accessToken: typeof accessToken === "string" ? accessToken : undefined,
      user:
        user && typeof user === "object" ? (user as AuthUser) : undefined,
    };
  } catch {
    return {
      ok: false,
      status: 0,
      statusText: "Network Error",
      message: `Could not reach the backend at ${API_BASE_URL}. Make sure the FastAPI server is running.`,
      fieldErrors: {},
    };
  }
}

export async function fetchOllamaModels(): Promise<{
  ok: boolean;
  models: string[];
  error?: string;
}> {
  try {
    const response = await fetch(`${OLLAMA_BASE_URL}/api/tags`, {
      method: "GET",
    });

    if (!response.ok) {
      return {
        ok: false,
        models: [],
        error: `Ollama returned ${response.status}`,
      };
    }

    const data: unknown = await response.json().catch(() => null);
    const rawModels =
      data && typeof data === "object" && Array.isArray((data as { models?: unknown }).models)
        ? (data as { models: unknown[] }).models
        : [];

    const models = rawModels
      .map((item) =>
        item && typeof item === "object" && typeof (item as { name?: unknown }).name === "string"
          ? (item as { name: string }).name
          : null,
      )
      .filter((name): name is string => Boolean(name));

    return { ok: true, models };
  } catch {
    return {
      ok: false,
      models: [],
      error: "Ollama is unavailable",
    };
  }
}

export async function postChat(
  query: string,
  model?: string,
  threadId = "default",
): Promise<{ ok: boolean; message: string }> {
  try {
    const response = await fetch(`${API_BASE_URL}/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
      },
      body: JSON.stringify(
        model
          ? { query, model, thread_id: threadId }
          : { query, thread_id: threadId },
      ),
      credentials: "omit",
    });

    const data: unknown = await response.json().catch(() => null);
    return {
      ok: response.ok,
      message: extractMessage(data, response.status),
    };
  } catch {
    return {
      ok: false,
      message: `Could not reach the backend at ${API_BASE_URL}. Make sure the FastAPI server is running.`,
    };
  }
}

export type ChatStreamCallbacks = {
  onStatus?: (status: string) => void;
  onToolStart?: (tool: string, status: string) => void;
  onToolEnd?: (tool: string) => void;
  onToken?: (token: string) => void;
  onDone?: () => void;
  onError?: (message: string) => void;
};

export async function streamChat(
  query: string,
  callbacks: ChatStreamCallbacks,
  model?: string,
  threadId = "default",
): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
      },
      body: JSON.stringify(
        model
          ? { query, model, thread_id: threadId }
          : { query, thread_id: threadId },
      ),
      credentials: "omit",
    });
  } catch {
    callbacks.onError?.(
      `Could not reach the backend at ${API_BASE_URL}. Make sure the FastAPI server is running.`,
    );
    return;
  }

  if (!response.ok || !response.body) {
    const data: unknown = await response.json().catch(() => null);
    callbacks.onError?.(extractMessage(data, response.status));
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      const line = frame
        .split("\n")
        .find((l) => l.startsWith("data: "));
      if (!line) continue;

      const raw = line.slice(6).trim();
      if (!raw) continue;

      try {
        const event = JSON.parse(raw) as {
          type?: string;
          status?: string;
          tool?: string;
          content?: string;
          detail?: string;
        };

        if (event.type === "status" && event.status) {
          callbacks.onStatus?.(event.status);
        } else if (event.type === "tool_start" && event.tool) {
          callbacks.onToolStart?.(event.tool, event.status ?? `Running ${event.tool}...`);
        } else if (event.type === "tool_end" && event.tool) {
          callbacks.onToolEnd?.(event.tool);
        } else if (event.type === "token" && event.content) {
          callbacks.onToken?.(event.content);
        } else if (event.type === "error") {
          callbacks.onError?.(event.detail ?? "Streaming error occurred.");
          return;
        } else if (event.type === "done") {
          callbacks.onDone?.();
          return;
        }
      } catch {
        // Ignore malformed SSE frames
      }
    }
  }

  callbacks.onDone?.();
}

export type ChatThreadSummary = {
  thread_id: string;
  last_message: string;
  updated_at: string;
};

export async function listChats(): Promise<ChatThreadSummary[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/chats`, {
      method: "GET",
      headers: {
        ...authHeaders(),
      },
      credentials: "omit",
    });
    if (!response.ok) return [];
    const data: unknown = await response.json().catch(() => []);
    return Array.isArray(data) ? (data as ChatThreadSummary[]) : [];
  } catch {
    return [];
  }
}

export async function getChatHistory(
  threadId = "default",
): Promise<Array<{ role: string; content: string; created_at: string }>> {
  try {
    const response = await fetch(
      `${API_BASE_URL}/chats/${encodeURIComponent(threadId)}`,
      {
        method: "GET",
        headers: {
          ...authHeaders(),
        },
        credentials: "omit",
      },
    );
    if (!response.ok) return [];
    const data: unknown = await response.json().catch(() => []);
    return Array.isArray(data) ? data : [];
  } catch {
    return [];
  }
}
