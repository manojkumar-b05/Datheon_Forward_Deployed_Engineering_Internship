import { useCallback, useEffect, useState } from "react";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "/api/v1";
const KEY = "vexora.token";

export const tokenStore = {
  get: (): string | null => localStorage.getItem(KEY) ?? sessionStorage.getItem(KEY),
  set(token: string, remember: boolean) { this.clear(); (remember ? localStorage : sessionStorage).setItem(KEY, token); },
  clear() { localStorage.removeItem(KEY); sessionStorage.removeItem(KEY); },
};

function detailToText(d: unknown): string {
  if (typeof d === "string") return d;
  if (Array.isArray(d)) return d.map((e) => (typeof e === "object" && e && "msg" in e ? String((e as { msg: string }).msg).replace(/^Value error, /, "") : String(e))).join(". ");
  return "Something went wrong";
}

interface Opts { method?: string; body?: unknown; form?: FormData; auth?: boolean }

export async function api<T>(path: string, opts: Opts = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const token = tokenStore.get();
  if (token && opts.auth !== false) headers.Authorization = `Bearer ${token}`;
  let body: BodyInit | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) { headers["Content-Type"] = "application/json"; body = JSON.stringify(opts.body); }
  let res: Response;
  try { res = await fetch(BASE + path, { method: opts.method ?? "GET", headers, body }); }
  catch { throw new ApiError(0, "Can't reach the Vexora API. Is the backend running on port 8000?"); }
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && opts.auth !== false) { tokenStore.clear(); window.dispatchEvent(new Event("vexora:unauthorized")); }
    throw new ApiError(res.status, detailToText(data?.detail));
  }
  return data as T;
}

export function useApi<T>(path: string | null, pollMs = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    if (!path) return;
    try { setData(await api<T>(path)); setError(null); }
    catch (e) { setError((e as Error).message); }
    finally { setLoading(false); }
  }, [path]);
  useEffect(() => {
    setLoading(true); load();
    if (!pollMs) return;
    const id = setInterval(load, pollMs);
    return () => clearInterval(id);
  }, [load, pollMs]);
  return { data, error, loading, reload: load };
}
