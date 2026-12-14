import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Button, Card, CardHead, ErrorNote, Input, PageHeader, Select, Spinner, Td, Th } from "../components/ui";
import { api, useApi } from "../lib/api";
import type { User } from "../lib/types";
import { ROLES, cx, fmtDate } from "../lib/utils";

export default function Users() {
  const { user: me } = useAuth();
  const { data, loading, reload } = useApi<User[]>("/users");
  const [err, setErr] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const [resetId, setResetId] = useState<string | null>(null); const [pw, setPw] = useState("");
  async function patch(id: string, body: object) {
    setErr(null); setMsg(null);
    try { await api(`/users/${id}`, { method: "PATCH", body }); reload(); } catch (e) { setErr((e as Error).message); }
  }
  async function reset(id: string) {
    setErr(null);
    try { await api(`/users/${id}/reset-password`, { method: "POST", body: { new_password: pw } }); setMsg("Password updated."); setResetId(null); setPw(""); } catch (e) { setErr((e as Error).message); }
  }
  if (loading && !data) return <Spinner />;
  return (
    <>
      <PageHeader title="Users" subtitle="New sign-ups start at Tier 1. Promote people to give them wider access." />
      <div className="mb-3 space-y-2"><ErrorNote message={err} />{msg && <div className="rounded-lg border border-ok/40 bg-ok/10 px-3 py-2 text-sm text-ok">{msg}</div>}</div>
      <Card className="overflow-x-auto"><CardHead title={`${data?.length ?? 0} accounts`} />
        <table className="w-full min-w-[760px]"><thead><tr><Th>Name</Th><Th>Email</Th><Th>Role</Th><Th>Last sign-in</Th><Th>Active</Th><Th /></tr></thead>
          <tbody>{data?.flatMap((u) => { const self = u.id === me?.id; return [
            <tr key={u.id} className="border-t border-line"><Td className="font-medium">{u.full_name}{self && <span className="ml-2 text-xs text-muted">(you)</span>}</Td><Td className="text-muted">{u.email}</Td>
              <Td><Select disabled={self} value={u.tier} onChange={(e) => patch(u.id!, { tier: Number(e.target.value) })} className="w-40">{[1, 2, 3, 4].map((t) => <option key={t} value={t}>{ROLES[t]} (tier {t})</option>)}</Select></Td>
              <Td className="text-muted">{fmtDate(u.last_login)}</Td>
              <Td><button disabled={self} onClick={() => patch(u.id!, { is_active: !u.is_active })} aria-label="Toggle active" className={cx("h-5 w-9 rounded-full p-0.5 transition disabled:opacity-40", u.is_active ? "bg-ok" : "bg-panel2")}><span className={cx("block h-4 w-4 rounded-full bg-white transition", u.is_active && "translate-x-4")} /></button></Td>
              <Td className="text-right"><Button onClick={() => setResetId(resetId === u.id ? null : u.id)}>Reset password</Button></Td></tr>,
            resetId === u.id ? <tr key={u.id + "r"} className="border-t border-line bg-panel2"><td colSpan={6} className="flex flex-wrap items-center gap-3 p-3">
              <Input type="password" value={pw} onChange={(e) => setPw(e.target.value)} placeholder="New password (10+ chars, letter + number)" className="max-w-sm" autoComplete="new-password" />
              <Button variant="primary" onClick={() => reset(u.id!)}>Set password</Button></td></tr> : null]; })}</tbody></table></Card>
    </>
  );
}
