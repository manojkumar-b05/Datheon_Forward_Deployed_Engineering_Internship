import { Card, CardHead, Empty, ErrorNote, PageHeader, Spinner, Stat, StatusBadge, Td, Th, TierBadge } from "../components/ui";
import { useApi } from "../lib/api";
import type { Dashboard, DocList, Health } from "../lib/types";
import { fmtDate, fmtNum } from "../lib/utils";

const up = (s: number) => (s > 3600 ? `${(s / 3600).toFixed(1)} h` : s > 60 ? `${Math.round(s / 60)} min` : `${Math.round(s)} s`);

export default function Monitoring() {
  const { data: h, error } = useApi<Health>("/health", 3000);
  const { data: d } = useApi<Dashboard>("/analytics/dashboard", 3000);
  const { data: failed } = useApi<DocList>("/documents?status=failed&limit=20", 5000);
  if (!h) return error ? <ErrorNote message={error} /> : <Spinner />;
  return (
    <>
      <PageHeader title="Pipeline Monitoring" subtitle="Live service, resource and vector store status" />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="API status" value={h.status === "ok" ? "Healthy" : "Degraded"} tone={h.status === "ok" ? "ok" : "bad"} hint={`v${h.version} · up ${up(h.uptime_seconds)}`} />
        <Stat label="CPU" value={`${h.cpu_percent}%`} />
        <Stat label="RAM" value={`${h.system_memory_percent}%`} hint={`${h.system_memory_available_gb} of ${h.system_memory_total_gb} GB free`} />
        <Stat label="Backend process" value={`${fmtNum(h.process_memory_mb)} MB`} hint={h.model_loaded ? "model loaded" : "model loads on first use"} />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card><CardHead title="Vector database" />
          <dl className="space-y-2 p-4 text-sm">{d && ([["Collection", d.vector_db.collection], ["Vectors stored", fmtNum(d.vector_db.vectors)], ["Distance metric", d.vector_db.distance_metric], ["Disk usage", `${d.vector_db.disk_mb} MB`],
            ["Embedding model", d.vector_db.embedding_model], ["Dimensions", d.vector_db.embedding_dim], ["Cached embeddings", fmtNum(d.vector_db.cached_embeddings)]] as const).map(([k, v]) => (
            <div key={k} className="flex justify-between gap-4"><dt className="text-muted">{k}</dt><dd className="truncate text-right tabular-nums">{v}</dd></div>))}</dl></Card>
        <Card><CardHead title="Ingestion by status" />
          <div className="space-y-2 p-4">{d?.by_status.length ? d.by_status.map((s) => <div key={String(s.key)} className="flex items-center justify-between"><StatusBadge status={String(s.key)} /><span className="tabular-nums">{s.count}</span></div>) : <p className="text-sm text-muted">No documents yet.</p>}</div></Card>
      </div>
      <Card className="mt-4 overflow-x-auto"><CardHead title="Failed ingestions" />
        {!failed?.items.length ? <Empty title="No failures" body="Corrupt, empty or unreadable files will be listed here with the reason." /> : (
          <table className="w-full min-w-[620px]"><thead><tr><Th>File</Th><Th>Tier</Th><Th>Reason</Th><Th>When</Th></tr></thead>
            <tbody>{failed.items.map((f) => <tr key={f.document_id} className="border-t border-line"><Td className="max-w-[220px] truncate">{f.filename}</Td><Td><TierBadge tier={f.access_tier} /></Td><Td className="text-bad">{f.error}</Td><Td className="text-muted">{fmtDate(f.ingestion_timestamp)}</Td></tr>)}</tbody></table>)}</Card>
    </>
  );
}
