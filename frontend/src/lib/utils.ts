export const TIERS: Record<number, { name: string; cls: string }> = {
  1: { name: "Public", cls: "bg-emerald-500/15 text-ok" },
  2: { name: "Internal", cls: "bg-sky-500/15 text-sky-400" },
  3: { name: "Confidential", cls: "bg-amber-500/15 text-amber" },
  4: { name: "Restricted", cls: "bg-red-500/15 text-bad" },
};
export const ROLES: Record<number, string> = { 1: "Viewer", 2: "Analyst", 3: "Manager", 4: "Admin" };
export const PALETTE = ["#7c5cff", "#f5a524", "#34d399", "#38bdf8", "#f472b6", "#a3e635", "#fb7185", "#22d3ee"];

export const fmtDate = (s: string | null | undefined) => (s ? new Date(s).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "-");
export const fmtNum = (n: number | null | undefined, d = 0) => (n === null || n === undefined ? "-" : n.toLocaleString(undefined, { maximumFractionDigits: d }));
export const fmtBytes = (b: number | null) => (b === null ? "-" : b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);
export const cx = (...a: (string | false | null | undefined)[]) => a.filter(Boolean).join(" ");
export const initials = (n: string) => n.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
