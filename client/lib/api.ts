const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ?? DEFAULT_API_BASE_URL
).replace(/\/+$/, "");

export type ApiFieldErrors = Record<string, string>;

export type AuthApiResult = {
  ok: boolean;
  status: number;
  statusText: string;
  message: string;
  fieldErrors: ApiFieldErrors;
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

    return {
      ok: response.ok,
      status: response.status,
      statusText: getStatusText(response.status, response.statusText),
      message: extractMessage(data, response.status),
      fieldErrors: extractFieldErrors(detail),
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
