import { Check, Eye, EyeOff, Layers, ShieldCheck, Zap } from "lucide-react";
import { FormEvent, ReactNode, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { Logo } from "../components/Layout";
import { Button, ErrorNote, Input, Label } from "../components/ui";

function Shell({ title, subtitle, children, footer }: { title: string; subtitle: string; children: ReactNode; footer: ReactNode }) {
  const feats = [
    [Layers, "Multi-format ingestion", "PDF, CSV and Markdown into one searchable vector index"],
    [ShieldCheck, "Tier-based access control", "Four clearance levels enforced on the server, never the browser"],
    [Zap, "Measured, not guessed", "Batch benchmarks built from real pipeline runs"],
  ] as const;
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <div className="relative hidden overflow-hidden border-r border-line bg-panel p-12 lg:flex lg:flex-col lg:justify-between">
        <div className="pointer-events-none absolute -left-24 top-1/3 h-96 w-96 rounded-full bg-accent/25 blur-[110px]" />
        <div className="pointer-events-none absolute -right-20 bottom-10 h-72 w-72 rounded-full bg-amber/15 blur-[110px]" />
        <div className="relative flex items-center gap-3"><Logo size={36} /><span className="text-2xl font-semibold tracking-tight">Vexora</span></div>
        <div className="relative max-w-md">
          <h2 className="text-4xl font-semibold leading-tight tracking-tight">Turn enterprise documents into searchable intelligence.</h2>
          <ul className="mt-9 space-y-5">
            {feats.map(([Icon, t, d]) => (
              <li key={t} className="flex gap-3.5"><div className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-accent/15 text-accent"><Icon className="h-[18px] w-[18px]" /></div>
                <div><div className="text-sm font-medium">{t}</div><div className="text-sm text-muted">{d}</div></div></li>
            ))}
          </ul>
        </div>
        <div className="relative text-xs text-muted">ChromaDB · all-MiniLM-L6-v2 · FastAPI · React</div>
      </div>
      <div className="flex items-center justify-center p-6">
        <div className="fade-in w-full max-w-[400px]">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden"><Logo /><span className="text-xl font-semibold">Vexora</span></div>
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          <p className="mb-6 mt-1 text-sm text-muted">{subtitle}</p>
          {children}
          <p className="mt-6 text-center text-sm text-muted">{footer}</p>
        </div>
      </div>
    </div>
  );
}

function Password({ value, onChange, id, placeholder, autoComplete }: { value: string; onChange: (v: string) => void; id: string; placeholder?: string; autoComplete: string }) {
  const [show, setShow] = useState(false);
  return (
    <div className="relative">
      <Input id={id} type={show ? "text" : "password"} value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} autoComplete={autoComplete} required className="pr-10" />
      <button type="button" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted hover:text-fg">
        {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  );
}

export function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState(""); const [pw, setPw] = useState(""); const [remember, setRemember] = useState(true);
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(null); setBusy(true);
    try { await login(email, pw, remember); } catch (x) { setErr((x as Error).message); setBusy(false); }
  }
  return (
    <Shell title="Welcome back" subtitle="Sign in to your Vexora workspace" footer={<>New to Vexora? <Link to="/signup" className="font-medium text-accent hover:underline">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <ErrorNote message={err} />
        <div><Label>Email</Label><Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" autoComplete="email" required autoFocus /></div>
        <div><Label>Password</Label><Password id="pw" value={pw} onChange={setPw} autoComplete="current-password" /></div>
        <label className="flex items-center gap-2 text-sm text-muted"><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} className="accent-[var(--c-accent)]" />Keep me signed in on this device</label>
        <Button variant="primary" type="submit" loading={busy} className="w-full">Sign in</Button>
      </form>
    </Shell>
  );
}

export function Signup() {
  const { signup } = useAuth();
  const [name, setName] = useState(""); const [email, setEmail] = useState("");
  const [pw, setPw] = useState(""); const [pw2, setPw2] = useState("");
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const rules = [["10+ characters", pw.length >= 10], ["A letter", /[A-Za-z]/.test(pw)], ["A number", /\d/.test(pw)], ["Passwords match", pw.length > 0 && pw === pw2]] as const;
  const valid = rules.every((r) => r[1]) && name.trim().length >= 2;
  async function submit(e: FormEvent) {
    e.preventDefault(); if (!valid) return; setErr(null); setBusy(true);
    try { await signup(name, email, pw); } catch (x) { setErr((x as Error).message); setBusy(false); }
  }
  return (
    <Shell title="Create your account" subtitle="Start exploring your documents in minutes" footer={<>Already have an account? <Link to="/login" className="font-medium text-accent hover:underline">Sign in</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <ErrorNote message={err} />
        <div><Label>Full name</Label><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Ada Lovelace" autoComplete="name" required autoFocus /></div>
        <div><Label>Work email</Label><Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" autoComplete="email" required /></div>
        <div><Label>Password</Label><Password id="pw" value={pw} onChange={setPw} autoComplete="new-password" /></div>
        <div><Label>Confirm password</Label><Password id="pw2" value={pw2} onChange={setPw2} autoComplete="new-password" /></div>
        <ul className="grid grid-cols-2 gap-x-3 gap-y-1 text-xs">
          {rules.map(([t, ok]) => <li key={t} className={ok ? "text-ok" : "text-muted"}><Check className={`mr-1 inline h-3 w-3 ${ok ? "" : "opacity-30"}`} />{t}</li>)}
        </ul>
        <Button variant="primary" type="submit" loading={busy} disabled={!valid} className="w-full">Create account</Button>
        <p className="text-center text-xs text-muted">New accounts start at Tier 1 (public). An administrator can grant higher access.</p>
      </form>
    </Shell>
  );
}
