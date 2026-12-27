export function isLocalOrLanHost(host: string): boolean {
  if (!host) return false;
  if (host === "127.0.0.1" || host === "localhost") return true;
  // Private RFC1918 IPv4 LAN ranges only
  return (
    /^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(host) ||
    /^192\.168\.\d{1,3}\.\d{1,3}$/.test(host) ||
    /^172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}$/.test(host)
  );
}

export function hasConfiguredBackend(): boolean {
  if (process.env.NEXT_PUBLIC_DBES_API_URL) return true;
  if (typeof window === "undefined") return false;
  return isLocalOrLanHost(window.location.hostname);
}

export function getApiBaseUrl(): string {
  if (process.env.NEXT_PUBLIC_DBES_API_URL) {
    return process.env.NEXT_PUBLIC_DBES_API_URL.replace(/\/+$/, "");
  }
  if (typeof window !== "undefined" && window.location.hostname) {
    const host = window.location.hostname;
    if (host === "127.0.0.1" || host === "localhost") {
      return "http://127.0.0.1:8000/api/v1";
    }
    if (isLocalOrLanHost(host) && window.location.protocol !== "https:") {
      return `http://${host}:8000/api/v1`;
    }
    // Cloud HTTPS origin without NEXT_PUBLIC_DBES_API_URL — avoid Mixed Content calls to :8000
    return "";
  }
  return "http://127.0.0.1:8000/api/v1";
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

  const baseUrl = getApiBaseUrl();
  if (!baseUrl) {
    throw new ApiClientError(
      0,
      "backend_not_configured",
      "No HTTPS backend API URL is configured for this cloud host.",
      "इस क्लाउड होस्ट के लिए कोई HTTPS बैकएंड API URL कॉन्फ़िगर नहीं है।"
    );
  }

  const res = await fetch(`${baseUrl}${path}`, {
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
