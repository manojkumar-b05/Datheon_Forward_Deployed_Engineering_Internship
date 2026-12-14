import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAuth } from "../auth/AuthContext";
import { Button, Card, CardHead, Empty, ErrorNote, Input, Label, PageHeader, Select, Spinner, Td, Th, chartTip } from "../components/ui";
import { api, useApi } from "../lib/api";
import type { BenchRun, BenchStatus } from "../lib/types";
import { fmtDate } from "../lib/utils";

const SIZES = [10, 50, 100, 200];
const axis = { tick: { fill: "var(--c-muted)", fontSize: 11 }, tickLine: false, axisLine: false } as const;

export default function Benchmarks() {
  const { user } = useAuth();
  const { data: status, reload: reloadStatus } = useApi<BenchStatus>("/benchmark/status", 2000);
  const { data: runs, reload: reloadRuns } = useApi<BenchRun[]>("/benchmark/results");
  const [sizes, setSizes] = useState<number[]>([10, 50]); const [repeats, setRepeats] = useState(2);
  const [sel, setSel] = useState<string>(""); const [err, setErr] = useState<string | null>(null);
  const done = (runs ?? []).filter((r) => r.status === "completed");
  useEffect(() => { if (!sel && done.length) setSel(done[0].run_id); }, [done, sel]);
  useEffect(() => { if (status && !status.running) reloadRuns(); }, [status?.running]); // eslint-disable-line
  const { data: run, loading } = useApi<BenchRun>(sel ? `/benchmark/results/${sel}` : null);

  async function start() {
    setErr(null);
    try { await api("/benchmark/run", { method: "POST", body: { batch_sizes: sizes, repeats } }); reloadStatus(); }
    catch (e) { setErr((e as Error).message); }
  }
  const agg = run?.aggregates ?? [];
  const stages = agg.map((a) => ({ batch: `${a.batch_size} docs`, Extraction: a.extraction_seconds.mean, Cleaning: a.cleaning_seconds.mean, Chunking: a.chunking_seconds.mean, Embedding: a.embedding_seconds.mean, Insertion: a.insertion_seconds.mean }));
  const speed = agg.map((a) => ({ batch: `${a.batch_size} docs`, "Docs/s": a.docs_per_second.mean, "Chunks/s": a.chunks_per_second.mean }));
  const mem = agg.map((a) => ({ batch: `${a.batch_size} docs`, "Peak MB": a.peak_memory_mb.mean, "Growth MB": a.memory_delta_mb.mean }));
  const cfg = run?.config;
  return (
    <>
      <PageHeader title="Batch Benchmarking" subtitle="Every figure on this page comes from a real execution of the real pipeline" />
      {user && user.tier >= 4 ? (
        <Card className="mb-4 p-4">
          <div className="flex flex-wrap items-end gap-5">
            <div><Label>Batch sizes (documents)</Label>
              <div className="flex gap-3">{SIZES.map((s) => <label key={s} className="flex items-center gap-1.5 text-sm"><input type="checkbox" className="accent-[var(--c-accent)]" checked={sizes.includes(s)}
                onChange={() => setSizes(sizes.includes(s) ? sizes.filter((x) => x !== s) : [...sizes, s].sort((a, b) => a - b))} />{s}</label>)}</div></div>
            <div className="w-28"><Label>Repeats</Label><Input type="number" min={1} max={10} value={repeats} onChange={(e) => setRepeats(Math.max(1, Math.min(10, +e.target.value || 1)))} /></div>
            <Button variant="primary" onClick={start} disabled={!sizes.length || !!status?.running} loading={!!status?.running}>{status?.running ? "Running…" : "Run benchmark"}</Button>
          </div>
          <p className="mt-3 text-xs text-muted">Uses a synthetic corpus (Markdown, CSV and PDF mix) with the embedding cache disabled. The model load is excluded from timings. Larger batches take longer on an 8 GB laptop. Start with 10 and 50.</p>
          {status?.running && <div className="mt-3"><div className="mb-1 flex justify-between text-xs text-muted"><span>{status.message}</span><span>{status.completed_steps}/{status.total_steps}</span></div>
            <div className="h-1.5 rounded-full bg-panel2"><div className="h-1.5 rounded-full bg-accent transition-all" style={{ width: `${(status.completed_steps / Math.max(1, status.total_steps)) * 100}%` }} /></div></div>}
          <div className="mt-3"><ErrorNote message={err} /></div>
        </Card>) : <p className="mb-4 text-sm text-muted">Only administrators can start benchmark runs. You can view completed results below.</p>}

      {!done.length ? <Card><Empty title="No benchmark results yet" body="Nothing is shown until a real run completes. Nothing here is estimated or pre-filled." /></Card> : (<>
        <div className="mb-4 flex flex-wrap items-center gap-3"><Select value={sel} onChange={(e) => setSel(e.target.value)} className="max-w-xs">{done.map((r) => <option key={r.run_id} value={r.run_id}>{fmtDate(r.created_at)}</option>)}</Select>
          {cfg && <span className="text-xs text-muted">{String(cfg.embedding_model)} · {String(cfg.chunking_mode)} chunks of {String(cfg.chunk_size)} · {String(cfg.repeats)} repeats · model load {String(cfg.model_load_seconds)} s (excluded)</span>}</div>
        {loading ? <Spinner /> : (<>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card><CardHead title="Time per stage (seconds, mean)" /><div className="h-72 p-3"><ResponsiveContainer><BarChart data={stages}><CartesianGrid stroke="var(--c-line)" vertical={false} /><XAxis dataKey="batch" {...axis} /><YAxis {...axis} width={40} /><Tooltip {...chartTip} /><Legend wrapperStyle={{ fontSize: 12 }} />
              {(["Extraction", "Cleaning", "Chunking", "Embedding", "Insertion"] as const).map((k, i) => <Bar key={k} dataKey={k} stackId="a" fill={["#38bdf8", "#a3e635", "#f5a524", "#7c5cff", "#f472b6"][i]} />)}</BarChart></ResponsiveContainer></div></Card>
            <Card><CardHead title="Throughput" /><div className="h-72 p-3"><ResponsiveContainer><LineChart data={speed}><CartesianGrid stroke="var(--c-line)" vertical={false} /><XAxis dataKey="batch" {...axis} /><YAxis {...axis} width={40} /><Tooltip {...chartTip} /><Legend wrapperStyle={{ fontSize: 12 }} />
              <Line dataKey="Docs/s" stroke="#7c5cff" strokeWidth={2} dot /><Line dataKey="Chunks/s" stroke="#f5a524" strokeWidth={2} dot /></LineChart></ResponsiveContainer></div></Card>
            <Card className="lg:col-span-2"><CardHead title="Memory (MB, process RSS)" /><div className="h-64 p-3"><ResponsiveContainer><BarChart data={mem}><CartesianGrid stroke="var(--c-line)" vertical={false} /><XAxis dataKey="batch" {...axis} /><YAxis {...axis} width={44} /><Tooltip {...chartTip} /><Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="Peak MB" fill="#7c5cff" radius={[4, 4, 0, 0]} /><Bar dataKey="Growth MB" fill="#34d399" radius={[4, 4, 0, 0]} /></BarChart></ResponsiveContainer></div></Card>
          </div>
          <Card className="mt-4 overflow-x-auto"><CardHead title="Summary (mean ± std dev across repeats)" />
            <table className="w-full min-w-[760px]"><thead><tr><Th>Batch</Th><Th>Runs</Th><Th>Total s</Th><Th>Docs/s</Th><Th>Extract s</Th><Th>Chunk s</Th><Th>Embed s</Th><Th>Insert s</Th><Th>Peak MB</Th><Th>Failed</Th></tr></thead>
              <tbody>{agg.map((a) => <tr key={a.batch_size} className="border-t border-line tabular-nums"><Td className="font-medium">{a.batch_size}</Td><Td>{a.runs}</Td><Td>{a.total_seconds.mean} ± {a.total_seconds.stdev}</Td><Td>{a.docs_per_second.mean}</Td>
                <Td>{a.extraction_seconds.mean}</Td><Td>{a.chunking_seconds.mean}</Td><Td>{a.embedding_seconds.mean}</Td><Td>{a.insertion_seconds.mean}</Td><Td>{a.peak_memory_mb.mean}</Td><Td>{a.failed_documents}</Td></tr>)}</tbody></table></Card>
        </>)}
      </>)}
    </>
  );
}
