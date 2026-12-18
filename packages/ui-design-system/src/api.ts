export function getApiBaseUrl(): string {
  if (typeof window !== "undefined" && window.location.hostname) {
    const host = window.location.hostname;
    if (host !== "127.0.0.1" && host !== "localhost") {
      return `http://${host}:8000/api/v1`;
    }
  }
  return process.env.NEXT_PUBLIC_DBES_API_URL || "http://127.0.0.1:8000/api/v1";
}

export const API_BASE_URL = getApiBaseUrl();

export class ApiClientError extends Error {
  status: number;
  code: string;
  messageHi?: string;

  constructor(status: number, code: string, message: string, messageHi?: string) {
    super(message);
    this.status = status;
    this.code = code;
    this.messageHi = messageHi;
  }
}

export async function dbesFetch<T>(
  path: string,
  options: RequestInit & { token?: string | null } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const finalHeaders: Record<string, string> = {
    ...(headers as Record<string, string>),
  };
  if (token) {
    finalHeaders["Authorization"] = `Bearer ${token}`;
  }
  if (!(rest.body instanceof FormData) && !finalHeaders["Content-Type"]) {
    finalHeaders["Content-Type"] = "application/json";
  }

  const res = await fetch(`${getApiBaseUrl()}${path}`, {
    ...rest,
    headers: finalHeaders,
    cache: "no-store",
  });

  if (!res.ok) {
    let payload: Record<string, unknown> = {};
    try {
      payload = await res.json();
    } catch {
      // non-json error
    }
    const errObj = (payload.error as Record<string, unknown>) || payload;
    throw new ApiClientError(
      res.status,
      String(errObj.code || `http_${res.status}`),
      String(errObj.message_en || errObj.message || `Request failed (${res.status})`),
      errObj.message_hi ? String(errObj.message_hi) : undefined
    );
  }
  return res.json() as Promise<T>;
}
