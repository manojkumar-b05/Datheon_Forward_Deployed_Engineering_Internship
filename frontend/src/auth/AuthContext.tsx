import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { api, tokenStore } from "../lib/api";
import type { Session, User } from "../lib/types";

interface Ctx {
  user: User | null; loading: boolean
  login: (email: string, password: string, remember: boolean) => Promise<void>
  signup: (full_name: string, email: string, password: string) => Promise<void>
  logout: () => Promise<void>
}
const AuthCtx = createContext<Ctx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(!!tokenStore.get());

  useEffect(() => {
    if (!tokenStore.get()) return;
    api<User>("/auth/me").then(setUser).catch(() => tokenStore.clear()).finally(() => setLoading(false));
  }, []);
  useEffect(() => {
    const h = () => setUser(null);
    window.addEventListener("vexora:unauthorized", h);
    return () => window.removeEventListener("vexora:unauthorized", h);
  }, []);

  const login = useCallback(async (email: string, password: string, remember: boolean) => {
    const s = await api<Session>("/auth/login", { method: "POST", body: { email, password }, auth: false });
    tokenStore.set(s.access_token, remember); setUser(s.user);
  }, []);
  const signup = useCallback(async (full_name: string, email: string, password: string) => {
    const s = await api<Session>("/auth/signup", { method: "POST", body: { full_name, email, password }, auth: false });
    tokenStore.set(s.access_token, true); setUser(s.user);
  }, []);
  const logout = useCallback(async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch { /* token may already be invalid */ }
    tokenStore.clear(); setUser(null);
  }, []);

  return <AuthCtx.Provider value={{ user, loading, login, signup, logout }}>{children}</AuthCtx.Provider>;
}

export function useAuth(): Ctx {
  const c = useContext(AuthCtx);
  if (!c) throw new Error("useAuth outside AuthProvider");
  return c;
}
