import { Trash2, X } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { Button, Card, CardHead, Empty, ErrorNote, Input, PageHeader, Select, Spinner, StatusBadge, Td, Th, TierBadge } from "../components/ui";
import { api, useApi } from "../lib/api";
import type { DocDetail, DocList, MetaSummary } from "../lib/types";
import { fmtBytes, fmtDate } from "../lib/utils";

const PAGE = 15;

function Drawer({ id, onClose, onDeleted }: { id: string; onClose: () => void; onDeleted: () => void }) {
  const { user } = useAuth();
  const { data: d, error, loading } = useApi<DocDetail>(`/documents/${id}?chunk_limit=30`);
  const [confirm, setConfirm] = useState(false); const [err, setErr] = useState<string | null>(null);
  async function del() { try { await api(`/documents/${id}`, { method: "DELETE" }); onDeleted(); } catch (e) { setErr((e as Error).message); } }
  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/50" onClick={onClose}>
      <aside onClick={(e) => e.stopPropagation()} className="fade-in h-full w-full max-w-xl overflow-y-auto border-l border-line bg-panel">
        <div className="sticky top-0 flex items-center justify-between border-b border-line bg-panel px-5 py-3"><h2 className="truncate font-medium">{d?.filename ?? "Document"}</h2>
          <button onClick={onClose} aria-label="Close" className="text-muted hover:text-fg"><X className="h-5 w-5" /></button></div>
        {loading ? <Spinner /> : d ? (
          <div className="space-y-5 p-5">
            <div className="grid grid-cols-2 gap-3 text-sm">
              {[["Status", <StatusBadge key="s" status={d.status} />], ["Tier", <TierBadge key="t" tier={d.access_tier} />], ["Department", <span key="d" className="capitalize">{d.department}</span>], ["Document date", d.document_date],
                ["File type", d.file_type], ["Size", fmtBytes(d.size_bytes)], ["Pages", d.page_count ?? "-"], ["Chunks", d.chunk_count], ["Ingested", fmtDate(d.ingestion_timestamp)], ["Metadata from", d.metadata_source ?? "-"]]
                .map(([k, v]) => <div key={String(k)}><div className="text-xs text-muted">{k}</div><div className="mt-0.5">{v}</div></div>)}
            </div>
            {d.error && <ErrorNote message={d.error} />}
            <div><div className="mb-2 text-sm font-medium">Chunks ({d.chunks.length} shown)</div>
              <div className="space-y-2">{d.chunks.map((c) => (
                <div key={c.chunk_id} className="rounded-lg border border-line bg-panel2 p-3 text-sm">
                  <div className="mb-1 flex justify-between text-xs text-muted"><span>#{c.metadata.chunk_index}{Number(c.metadata.page_number) >= 0 && ` · page ${c.metadata.page_number}`}{c.metadata.section ? ` · ${c.metadata.section}` : ""}</span><span>{c.chunk_id}</span></div>
                  {c.text}</div>))}</div></div>
            {user && user.tier >= 4 && (
              <div className="border-t border-line pt-4"><ErrorNote message={err} />
                {confirm ? <div className="flex items-center gap-2"><span className="text-sm text-muted">Delete document and all vectors?</span><Button variant="danger" onClick={del}>Yes, delete</Button><Button onClick={() => setConfirm(false)}>Cancel</Button></div>
                  : <Button variant="danger" onClick={() => setConfirm(true)}><Trash2 className="h-4 w-4" />Delete document</Button>}</div>)}
          </div>) : <div className="p-5"><ErrorNote message={error} /></div>}
      </aside>
    </div>
  );
}

export default function Explorer() {
  const [q, setQ] = useState(""); const [dept, setDept] = useState(""); const [ft, setFt] = useState(""); const [status, setStatus] = useState("");
  const [page, setPage] = useState(0); const [open, setOpen] = useState<string | null>(null);
  const { data: meta } = useApi<MetaSummary>("/metadata/summary");
  const qs = new URLSearchParams({ limit: String(PAGE), offset: String(page * PAGE) });
  if (q) qs.set("q", q); if (dept) qs.set("department", dept); if (ft) qs.set("file_type", ft); if (status) qs.set("status", status);
  const { data, error, loading, reload } = useApi<DocList>(`/documents?${qs}`, 5000);
  const reset = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPage(0); };
  return (
    <>
      <PageHeader title="Document Explorer" subtitle="Browse everything within your clearance" />
      <Card>
        <div className="grid gap-3 border-b border-line p-4 sm:grid-cols-2 lg:grid-cols-4">
          <Input placeholder="Search filename…" value={q} onChange={(e) => reset(setQ)(e.target.value)} />
          <Select value={dept} onChange={(e) => reset(setDept)(e.target.value)}><option value="">All departments</option>{meta?.departments.map((d) => <option key={d.key}>{d.key}</option>)}</Select>
          <Select value={ft} onChange={(e) => reset(setFt)(e.target.value)}><option value="">All file types</option><option value="pdf">PDF</option><option value="csv">CSV</option><option value="markdown">Markdown</option></Select>
          <Select value={status} onChange={(e) => reset(setStatus)(e.target.value)}><option value="">All statuses</option><option>completed</option><option>failed</option><option>queued</option><option>processing</option></Select>
        </div>
        {loading && !data ? <Spinner /> : error ? <div className="p-4"><ErrorNote message={error} /></div> : !data?.items.length ? (
          <Empty title="No documents found" body="Nothing matches these filters within your access tier." />
        ) : (
          <div className="overflow-x-auto"><table className="w-full min-w-[760px]"><thead><tr><Th>File</Th><Th>Type</Th><Th>Department</Th><Th>Tier</Th><Th>Date</Th><Th>Chunks</Th><Th>Status</Th></tr></thead>
            <tbody>{data.items.map((r) => (
              <tr key={r.document_id} onClick={() => setOpen(r.document_id)} className="cursor-pointer border-t border-line hover:bg-panel2">
                <Td className="max-w-[260px] truncate font-medium">{r.filename}</Td><Td className="uppercase text-muted">{r.file_type}</Td><Td className="capitalize">{r.department}</Td>
                <Td><TierBadge tier={r.access_tier} /></Td><Td>{r.document_date}</Td><Td>{r.chunk_count}</Td><Td><StatusBadge status={r.status} /></Td></tr>))}</tbody></table></div>)}
        {data && data.total > PAGE && (
          <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm text-muted">
            <span>{page * PAGE + 1}-{Math.min((page + 1) * PAGE, data.total)} of {data.total}</span>
            <div className="flex gap-2"><Button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</Button><Button disabled={(page + 1) * PAGE >= data.total} onClick={() => setPage(page + 1)}>Next</Button></div></div>)}
      </Card>
      {open && <Drawer id={open} onClose={() => setOpen(null)} onDeleted={() => { setOpen(null); reload(); }} />}
    </>
  );
}
