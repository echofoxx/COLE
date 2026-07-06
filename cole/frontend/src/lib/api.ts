import { useAuth } from "../store/auth";

const BASE = ""; // same-origin; dev proxy forwards /api to backend

function authHeaders(): Record<string, string> {
  const token = useAuth.getState().session?.token;
  return token ? { "X-COLE-Token": token } : {};
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const j = await res.json();
      detail = j.detail || detail;
    } catch {
      /* ignore */
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const api = {
  async get<T>(path: string): Promise<T> {
    const res = await fetch(`${BASE}${path}`, { headers: { ...authHeaders() } });
    return handle<T>(res);
  },
  async post<T>(path: string, body?: unknown): Promise<T> {
    const res = await fetch(`${BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    return handle<T>(res);
  },
  async put<T>(path: string, body: unknown): Promise<T> {
    const res = await fetch(`${BASE}${path}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify(body),
    });
    return handle<T>(res);
  },
  async patch<T>(path: string): Promise<T> {
    const res = await fetch(`${BASE}${path}`, { method: "PATCH", headers: { ...authHeaders() } });
    return handle<T>(res);
  },
  async del<T>(path: string): Promise<T> {
    const res = await fetch(`${BASE}${path}`, { method: "DELETE", headers: { ...authHeaders() } });
    return handle<T>(res);
  },
  async upload<T>(path: string, file: File): Promise<T> {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`${BASE}${path}`, { method: "POST", headers: { ...authHeaders() }, body: fd });
    return handle<T>(res);
  },
};
