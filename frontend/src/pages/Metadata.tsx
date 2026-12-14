import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Button, Card, CardHead, Empty, ErrorNote, Input, PageHeader, Select, Spinner, Stat, Td, Th, TierBadge } from "../components/ui";
import { api, useApi } from "../lib/api";
import type { DocList, DocRow, MetaSummary } from "../lib/types";
import { TIERS } from "../lib/utils";

function EditRow({ doc, maxTier, onDone }: { doc: DocRow; maxTier: number; onDone: () => void }) {
  const [dept, setDept] = useState(doc.department); const [tier, setTier] = useState(String(doc.access_tier)); const [date, setDate] = useState(doc.document_date);
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  async function save() {
    setBusy(true); setErr(null);
    try { await api(`/documents/${doc.document_id}/metadata`, { method: "PATCH", body: { department: dept, access_tier: Number(tier), document_date: date } }); onDone(); }
    catch (e) { setErr((e as Error).message); setBusy(false); }
  }
  return (
    <tr className="border-t border-line bg-panel2"><td colSpan={6} className="p-4">
      <div className="grid gap-3 sm:grid-cols-4">
        <Input value={dept} onChange={(e) => setDept(e.target.value)} aria-label="Department" />
        <Select value={tier} onChange={(e) => setTier(e.target.value)} aria-label="Tier">{[1, 2, 3, 4].filter((t) => t <= maxTier).map((t) => <option key={t} value={t}>{t} · {TIERS[t].name}</option>)}</Select>
        <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} aria-label="Date" />
        <div className="flex gap-2"><Button variant="primary" loading={busy} onClick={save}>Save</Button><Button onClick={onDone}>Cancel</Button></div>
      </div>
      <p className="mt-2 text-xs text-muted">Updates the registry and every stored vector for this document.</p>
      <div className="mt-2"><ErrorNote message={err} /></div>
    </td></tr>
  );
}

export default function Metadata() {
  const { user } = useAuth();
  const canEdit = (user?.tier ?? 0) >= 3;
  const { data: meta, reload: reloadMeta } = useApi<MetaSummary>("/metadata/summary");
  const { data, loading, error, reload } = useApi<DocList>("/documents?limit=100&status=completed");
  const [editing, setEditing] = useState<string | null>(null);
  if (loading && !data) return <Spinner />;
  return (
    <>
      <PageHeader title="Metadata Management" subtitle="Department, access tier and date travel with every chunk" />
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Departments" value={meta?.departments.length ?? 0} hint={meta?.departments.map((d) => d.key).join(", ") || "none yet"} />
        <Stat label="Tiers in use" value={meta?.tiers.length ?? 0} hint={meta?.tiers.map((t) => `T${t.key}: ${t.count}`).join(" · ") || "none yet"} />
        <Stat label="Date range" value={<span className="text-lg">{meta?.date_range.min_date ?? "-"}</span>} hint={meta?.date_range.max_date ? `to ${meta.date_range.max_date}` : undefined} />
      </div>
      <Card className="mt-4 overflow-x-auto">
        <CardHead title="Documents" right={!canEdit ? <span className="text-xs text-muted">Editing requires Tier 3+</span> : undefined} />
        <ErrorNote message={error} />
        {!data?.items.length ? <Empty title="No completed documents" body="Ingest documents first, then manage their metadata here." /> : (
          <table className="w-full min-w-[680px]"><thead><tr><Th>File</Th><Th>Department</Th><Th>Tier</Th><Th>Date</Th><Th>Source</Th><Th /></tr></thead>
            <tbody>{data.items.flatMap((d) => [
              <tr key={d.document_id} className="border-t border-line"><Td className="max-w-[240px] truncate">{d.filename}</Td><Td className="capitalize">{d.department}</Td><Td><TierBadge tier={d.access_tier} /></Td>
                <Td>{d.document_date}</Td><Td className="text-muted">{d.metadata_source}</Td>
                <Td className="text-right">{canEdit && <Button onClick={() => setEditing(editing === d.document_id ? null : d.document_id)}>Edit</Button>}</Td></tr>,
              editing === d.document_id ? <EditRow key={d.document_id + "e"} doc={d} maxTier={user?.tier ?? 1} onDone={() => { setEditing(null); reload(); reloadMeta(); }} /> : null])}</tbody></table>)}
      </Card>
    </>
  );
}
