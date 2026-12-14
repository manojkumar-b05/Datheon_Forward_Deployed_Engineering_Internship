import { FormEvent, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Button, Card, CardHead, ErrorNote, Input, Label, PageHeader, TierBadge } from "../components/ui";
import { api, useApi } from "../lib/api";
import type { SysConfig } from "../lib/types";
import { ROLES, TIERS, fmtDate } from "../lib/utils";

export default function Settings() {
  const { user } = useAuth();
  const { data: cfg } = useApi<SysConfig>("/system/config");
  const [cur, setCur] = useState(""); const [next, setNext] = useState("");
  const [err, setErr] = useState<string | null>(null); const [ok, setOk] = useState(false); const [busy, setBusy] = useState(false);
  async function change(e: FormEvent) {
    e.preventDefault(); setErr(null); setOk(false); setBusy(true);
    try { await api("/auth/change-password", { method: "POST", body: { current_password: cur, new_password: next } }); setOk(true); setCur(""); setNext(""); }
    catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  if (!user) return null;
  return (
    <>
      <PageHeader title="Settings" subtitle="Your account and the pipeline configuration" />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card><CardHead title="Profile" />
          <dl className="space-y-2.5 p-4 text-sm">
            {([["Name", user.full_name], ["Email", user.email ?? "-"], ["Role", ROLES[user.tier]], ["Member since", fmtDate(user.created_at)], ["Last sign-in", fmtDate(user.last_login)]] as const).map(([k, v]) => <div key={k} className="flex justify-between"><dt className="text-muted">{k}</dt><dd>{v}</dd></div>)}
            <div className="flex items-center justify-between"><dt className="text-muted">Clearance</dt><dd><TierBadge tier={user.tier} /></dd></div>
            <p className="pt-1 text-xs text-muted">Your clearance is stored on the server. You can see documents up to Tier {user.tier} ({TIERS[user.tier].name}). Only an administrator can change it.</p>
          </dl></Card>
        <Card><CardHead title="Change password" />
          <form onSubmit={change} className="space-y-3 p-4">
            <div><Label>Current password</Label><Input type="password" value={cur} onChange={(e) => setCur(e.target.value)} autoComplete="current-password" required /></div>
            <div><Label>New password</Label><Input type="password" value={next} onChange={(e) => setNext(e.target.value)} autoComplete="new-password" required placeholder="10+ characters with a letter and a number" /></div>
            <ErrorNote message={err} />{ok && <div className="rounded-lg border border-ok/40 bg-ok/10 px-3 py-2 text-sm text-ok">Password updated.</div>}
            <Button variant="primary" type="submit" loading={busy}>Update password</Button></form></Card>
        <Card className="lg:col-span-2"><CardHead title="Pipeline configuration (read-only)" />
          <dl className="grid gap-x-8 gap-y-2.5 p-4 text-sm sm:grid-cols-2">
            {cfg && ([["Embedding model", cfg.embedding_model], ["Embedding batch size", cfg.embedding_batch_size], ["Chunking mode", cfg.chunking_mode], ["Chunk size / overlap", `${cfg.chunk_size_tokens} / ${cfg.chunk_overlap_tokens} tokens`],
              ["Vector collection", cfg.collection], ["Distance metric", cfg.distance_metric], ["Max upload", `${cfg.max_upload_mb} MB`]] as const).map(([k, v]) => <div key={k} className="flex justify-between gap-4"><dt className="text-muted">{k}</dt><dd className="truncate text-right">{v}</dd></div>)}
          </dl><p className="px-4 pb-4 text-xs text-muted">Change these in backend/.env, then restart the API.</p></Card>
      </div>
    </>
  );
}
