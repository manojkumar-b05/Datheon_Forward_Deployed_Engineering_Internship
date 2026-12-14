import { SearchIcon } from "lucide-react";
import { FormEvent, useState } from "react";
import { Button, Card, Empty, ErrorNote, Input, Label, PageHeader, Select, Spinner, TierBadge } from "../components/ui";
import { api, useApi } from "../lib/api";
import type { MetaSummary, SearchResponse } from "../lib/types";
import { useAuth } from "../auth/AuthContext";
import { TIERS } from "../lib/utils";

export default function Search() {
  const { user } = useAuth();
  const { data: meta } = useApi<MetaSummary>("/metadata/summary");
  const [query, setQuery] = useState(""); const [topK, setTopK] = useState(5);
  const [dept, setDept] = useState(""); const [ft, setFt] = useState(""); const [from, setFrom] = useState(""); const [to, setTo] = useState("");
  const [tier, setTier] = useState("");
  const [res, setRes] = useState<SearchResponse | null>(null); const [ms, setMs] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);

  async function run(e: FormEvent) {
    e.preventDefault(); setErr(null); setBusy(true);
    const body: Record<string, unknown> = { query, top_k: topK };
    if (dept) body.departments = [dept]; if (ft) body.file_types = [ft]; if (from) body.date_from = from; if (to) body.date_to = to; if (tier) body.max_tier = Number(tier);
    const t0 = performance.now();
    try { setRes(await api<SearchResponse>("/search", { method: "POST", body })); setMs(performance.now() - t0); }
    catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  return (
    <>
      <PageHeader title="Vector Search" subtitle="Ask in natural language. Results are ranked by cosine similarity." />
      <Card className="p-4">
        <form onSubmit={run} className="space-y-3">
          <div className="flex gap-2">
            <div className="relative flex-1"><SearchIcon className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
              <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="e.g. What is the policy for lost devices?" className="pl-9" required maxLength={1000} autoFocus /></div>
            <Button variant="primary" type="submit" loading={busy}>Search</Button>
          </div>
          <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <div><Label>Department</Label><Select value={dept} onChange={(e) => setDept(e.target.value)}><option value="">Any</option>{meta?.departments.map((d) => <option key={d.key}>{d.key}</option>)}</Select></div>
            <div><Label>File type</Label><Select value={ft} onChange={(e) => setFt(e.target.value)}><option value="">Any</option><option value="pdf">PDF</option><option value="csv">CSV</option><option value="markdown">Markdown</option></Select></div>
            <div><Label>From</Label><Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></div>
            <div><Label>To</Label><Input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></div>
            <div><Label>Max tier</Label><Select value={tier} onChange={(e) => setTier(e.target.value)}><option value="">Up to mine ({user?.tier})</option>{[1, 2, 3, 4].filter((t) => t <= (user?.tier ?? 1)).map((t) => <option key={t} value={t}>{t} · {TIERS[t].name}</option>)}</Select></div>
            <div><Label>Results: {topK}</Label><input type="range" min={1} max={20} value={topK} onChange={(e) => setTopK(+e.target.value)} className="mt-2 w-full accent-[var(--c-accent)]" /></div>
          </div>
        </form>
      </Card>
      <div className="mt-4 space-y-3">
        <ErrorNote message={err} />
        {busy && <Spinner />}
        {res && !busy && (<>
          <div className="text-sm text-muted">{res.count} result{res.count === 1 ? "" : "s"}{ms !== null && ` in ${ms.toFixed(0)} ms (round trip)`} · searching tiers 1-{res.effective_max_tier}</div>
          {res.count === 0 ? <Card><Empty title="No matches" body="Try different wording, remove filters, or check that documents exist within your access tier." /></Card> :
            res.results.map((h) => (
              <Card key={h.chunk_id} className="fade-in p-4">
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <span className="font-medium">{h.filename}</span><TierBadge tier={h.access_tier} />
                  <span className="rounded-md bg-panel2 px-2 py-0.5 text-xs capitalize text-muted">{h.department}</span>
                  <span className="text-xs text-muted">{h.document_date}{h.page_number ? ` · page ${h.page_number}` : ""}{h.section ? ` · ${h.section}` : ""}</span>
                  <div className="ml-auto flex items-center gap-2"><div className="h-1.5 w-24 rounded-full bg-panel2"><div className="h-1.5 rounded-full bg-accent" style={{ width: `${Math.max(2, h.similarity * 100)}%` }} /></div>
                    <span className="w-12 text-right text-sm font-semibold tabular-nums">{(h.similarity * 100).toFixed(1)}%</span></div>
                </div>
                <p className="text-sm leading-relaxed text-muted">{h.text}</p>
                <div className="mt-2 text-xs text-muted">Source: {h.source} · chunk {h.chunk_index}</div>
              </Card>))}
        </>)}
      </div>
    </>
  );
}
