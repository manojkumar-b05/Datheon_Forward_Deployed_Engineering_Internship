import { Loader2 } from "lucide-react";
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";
import { TIERS, cx } from "../lib/utils";

export const Card = ({ children, className = "" }: { children: ReactNode; className?: string }) => (
  <div className={cx("rounded-xl border border-line bg-panel", className)}>{children}</div>
);
export const CardHead = ({ title, right }: { title: string; right?: ReactNode }) => (
  <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
    <h3 className="text-sm font-medium">{title}</h3>{right}
  </div>
);
export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div><h1 className="text-xl font-semibold tracking-tight">{title}</h1>{subtitle && <p className="mt-0.5 text-sm text-muted">{subtitle}</p>}</div>
      {actions}
    </div>
  );
}
type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger"; loading?: boolean };
export function Button({ variant = "ghost", loading, className, children, disabled, ...p }: BtnProps) {
  const v = { primary: "bg-accent text-accent-fg hover:opacity-90", ghost: "border border-line bg-panel2 hover:border-accent/60", danger: "border border-bad/40 text-bad hover:bg-bad/10" }[variant];
  return (
    <button {...p} disabled={disabled || loading} className={cx("inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50", v, className)}>
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}{children}
    </button>
  );
}
const field = "w-full rounded-lg border border-line bg-panel2 px-3 py-2 text-sm outline-none transition placeholder:text-muted focus:border-accent";
export const Input = (p: InputHTMLAttributes<HTMLInputElement>) => <input {...p} className={cx(field, p.className)} />;
export const Select = (p: SelectHTMLAttributes<HTMLSelectElement>) => <select {...p} className={cx(field, p.className)} />;
export const Label = ({ children }: { children: ReactNode }) => <label className="mb-1 block text-xs font-medium text-muted">{children}</label>;
export const TierBadge = ({ tier }: { tier: number }) => (
  <span className={cx("inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium", TIERS[tier]?.cls)}>{tier} · {TIERS[tier]?.name}</span>
);
export function StatusBadge({ status }: { status: string }) {
  const m: Record<string, string> = { completed: "bg-emerald-500/15 text-ok", failed: "bg-red-500/15 text-bad", processing: "bg-violet-500/15 text-accent", queued: "bg-zinc-500/20 text-muted" };
  return <span className={cx("rounded-md px-2 py-0.5 text-xs font-medium capitalize", m[status] ?? m.queued)}>{status}</span>;
}
export const Stat = ({ label, value, hint, tone }: { label: string; value: ReactNode; hint?: string; tone?: "bad" | "ok" }) => (
  <Card className="p-4">
    <div className="text-xs text-muted">{label}</div>
    <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
    {hint && <div className={cx("mt-0.5 text-xs", tone === "bad" ? "text-bad" : tone === "ok" ? "text-ok" : "text-muted")}>{hint}</div>}
  </Card>
);
export const Empty = ({ title, body, action }: { title: string; body: string; action?: ReactNode }) => (
  <div className="flex flex-col items-center gap-2 px-6 py-12 text-center">
    <div className="font-medium">{title}</div><p className="max-w-sm text-sm text-muted">{body}</p>{action}
  </div>
);
export const ErrorNote = ({ message }: { message: string | null }) =>
  message ? <div className="rounded-lg border border-bad/40 bg-bad/10 px-3 py-2 text-sm text-bad">{message}</div> : null;
export const Spinner = () => <div className="flex justify-center py-10"><Loader2 className="h-5 w-5 animate-spin text-muted" /></div>;
export const Th = ({ children, className = "" }: { children?: ReactNode; className?: string }) => <th className={cx("px-4 py-2 text-left text-xs font-medium text-muted", className)}>{children}</th>;
export const Td = ({ children, className = "" }: { children?: ReactNode; className?: string }) => <td className={cx("px-4 py-2.5 text-sm", className)}>{children}</td>;
export const chartTip = { contentStyle: { background: "var(--c-panel2)", border: "1px solid var(--c-line)", borderRadius: 8, fontSize: 12, color: "var(--c-fg)" }, cursor: { fill: "rgba(124,92,255,.08)" } };
