import { FileUp, Lock, X } from "lucide-react";
import { DragEvent, FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { Button, Card, CardHead, ErrorNote, Input, Label, PageHeader, Select, StatusBadge, Td, Th } from "../components/ui";
import { api } from "../lib/api";
import type { UploadResponse } from "../lib/types";
import { TIERS, cx, fmtBytes } from "../lib/utils";

interface Tracked { filename: string; id: string | null; status: string; message: string; chunks?: number; error?: string | null }

export default function Ingestion() {
  const { user } = useAuth();
  const [files, setFiles] = useState<File[]>([]);
  const [sidecar, setSidecar] = useState<File | null>(null);
  const [dept, setDept] = useState(""); const [tier, setTier] = useState(""); const [date, setDate] = useState("");
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const [rows, setRows] = useState<Tracked[]>([]);
  const [summary, setSummary] = useState<UploadResponse | null>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const pending = rows.filter((r) => r.id && ["queued", "processing"].includes(r.status));
    if (!pending.length) return;
    const t = setInterval(async () => {
      const upd = await Promise.all(pending.map((r) => api<{ status: string; chunk_count: number; error: string | null }>(`/ingestion/status/${r.id}`).catch(() => null)));
      setRows((cur) => cur.map((r) => { const i = pending.findIndex((p) => p.id === r.id); const u = i >= 0 ? upd[i] : null; return u ? { ...r, status: u.status, chunks: u.chunk_count, error: u.error } : r; }));
    }, 1500);
    return () => clearInterval(t);
  }, [rows]);

  if (!user || user.tier < 3) {
    return (<><PageHeader title="Ingestion" />
      <Card className="flex flex-col items-center gap-3 px-6 py-14 text-center"><Lock className="h-8 w-8 text-muted" />
        <div className="font-medium">Your account can't ingest documents</div>
        <p className="max-w-md text-sm text-muted">Uploading requires Tier 3 (Manager) or higher. You're Tier {user?.tier}. Ask an administrator to raise your access. You can still <Link to="/search" className="text-accent hover:underline">search</Link> everything within your tier.</p></Card></>);
  }

  const addFiles = (fl: FileList | null) => { if (fl) setFiles((cur) => [...cur, ...Array.from(fl)]); };
  const onDrop = (e: DragEvent) => { e.preventDefault(); setDrag(false); addFiles(e.dataTransfer.files); };

  async function submit(e: FormEvent) {
    e.preventDefault(); setErr(null); setBusy(true);
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    if (sidecar) form.append("metadata_file", sidecar);
    if (dept.trim()) form.append("department", dept.trim());
    if (tier) form.append("access_tier", tier);
    if (date) form.append("document_date", date);
    try {
      const r = await api<UploadResponse>("/documents/upload", { method: "POST", form });
      setSummary(r);
      setRows(r.results.map((x) => ({ filename: x.filename, id: x.document_id, status: x.status === "queued" ? "queued" : x.status, message: x.message })));
      setFiles([]);
    } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }

  return (
    <>
      <PageHeader title="Document Ingestion" subtitle="Upload PDF, CSV or Markdown files. They're validated, cleaned, chunked, embedded and stored." />
      <form onSubmit={submit} className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <Card className="p-4">
          <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop} onClick={() => input.current?.click()}
            className={cx("flex cursor-pointer flex-col items-center gap-2 rounded-xl border-2 border-dashed px-6 py-12 text-center transition", drag ? "border-accent bg-accent/10" : "border-line hover:border-accent/50")}>
            <FileUp className="h-8 w-8 text-accent" />
            <div className="font-medium">Drop files here or click to browse</div>
            <div className="text-xs text-muted">.pdf · .csv · .md — up to 25 MB each — duplicates are detected automatically</div>
            <input ref={input} type="file" multiple accept=".pdf,.csv,.md,.markdown" className="hidden" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
          </div>
          {files.length > 0 && (
            <ul className="mt-3 divide-y divide-line rounded-lg border border-line">
              {files.map((f, i) => (
                <li key={i} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                  <span className="truncate">{f.name}</span><span className="flex shrink-0 items-center gap-3 text-xs text-muted">{fmtBytes(f.size)}
                    <button type="button" aria-label="Remove" onClick={() => setFiles(files.filter((_, j) => j !== i))} className="hover:text-bad"><X className="h-4 w-4" /></button></span>
                </li>))}
            </ul>)}
        </Card>
        <Card className="space-y-3 p-4">
          <div className="text-sm font-medium">Metadata</div>
          <div><Label>Department</Label><Input value={dept} onChange={(e) => setDept(e.target.value)} placeholder="e.g. finance (optional if using a sidecar)" /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><Label>Access tier</Label>
              <Select value={tier} onChange={(e) => setTier(e.target.value)}><option value="">From sidecar (else Tier 1)</option>{[1, 2, 3, 4].filter((t) => t <= user.tier).map((t) => <option key={t} value={t}>{t} · {TIERS[t].name}</option>)}</Select></div>
            <div><Label>Document date</Label><Input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></div>
          </div>
          <div><Label>Sidecar metadata file (optional)</Label>
            <Input type="file" accept=".json,.csv" onChange={(e) => setSidecar(e.target.files?.[0] ?? null)} className="file:mr-3 file:rounded file:border-0 file:bg-panel file:px-2 file:py-1 file:text-xs file:text-fg" />
            <p className="mt-1 text-xs text-muted">JSON or CSV with per-file department, access_tier, document_date. Form values win over the sidecar.</p></div>
          <ErrorNote message={err} />
          <Button variant="primary" type="submit" loading={busy} disabled={!files.length} className="w-full">Ingest {files.length || ""} file{files.length === 1 ? "" : "s"}</Button>
        </Card>
      </form>
      {rows.length > 0 && (
        <Card className="mt-4 overflow-x-auto">
          <CardHead title="Results" right={summary && <span className="text-xs text-muted">{summary.accepted} accepted · {summary.duplicates} duplicate · {summary.rejected} rejected</span>} />
          <table className="w-full min-w-[560px]"><thead><tr><Th>File</Th><Th>Status</Th><Th>Chunks</Th><Th>Details</Th></tr></thead>
            <tbody>{rows.map((r, i) => (
              <tr key={i} className="border-t border-line"><Td className="max-w-[260px] truncate">{r.filename}</Td>
                <Td>{["duplicate", "rejected"].includes(r.status) ? <span className={cx("rounded-md px-2 py-0.5 text-xs font-medium", r.status === "rejected" ? "bg-red-500/15 text-bad" : "bg-amber-500/15 text-amber")}>{r.status}</span> : <StatusBadge status={r.status} />}</Td>
                <Td>{r.chunks ?? "-"}</Td><Td className="text-muted">{r.error || r.message}</Td></tr>))}</tbody></table>
        </Card>)}
    </>
  );
}
