import { Background, Controls, Handle, Position, ReactFlow, type Edge, type Node, type NodeProps } from "@xyflow/react";
import { Boxes, Brackets, Database, Eraser, FileInput, ScanText, type LucideIcon } from "lucide-react";
import { useMemo, useState } from "react";
import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { Card, CardHead, Empty, ErrorNote, PageHeader, Spinner, chartTip } from "../components/ui";
import { useApi } from "../lib/api";
import type { EmbMap, Graph, GraphNode, Preview } from "../lib/types";
import { PALETTE, cx } from "../lib/utils";

const ICONS: Record<string, LucideIcon> = { upload: FileInput, extract: ScanText, clean: Eraser, chunk: Brackets, embed: Boxes, store: Database };
const POS: Record<string, { x: number; y: number }> = {
  upload: { x: 0, y: 0 }, extract: { x: 300, y: 0 }, clean: { x: 600, y: 0 },
  chunk: { x: 600, y: 200 }, embed: { x: 300, y: 200 }, store: { x: 0, y: 200 },
};
const RING: Record<GraphNode["status"], string> = {
  idle: "border-line", ok: "border-ok/50 shadow-[0_0_24px_-6px_var(--c-ok)]", active: "border-accent shadow-[0_0_28px_-4px_var(--c-accent)]",
  warn: "border-amber/60 shadow-[0_0_24px_-6px_var(--c-amber)]", error: "border-bad/60 shadow-[0_0_24px_-6px_var(--c-bad)]",
};
const DOT: Record<GraphNode["status"], string> = { idle: "bg-muted", ok: "bg-ok", active: "bg-accent animate-pulse", warn: "bg-amber", error: "bg-bad" };

function StageNode({ data, selected }: NodeProps) {
  const n = (data as unknown as { node: GraphNode }).node;
  const Icon = ICONS[n.id];
  const rev = ["chunk", "embed", "store"].includes(n.id); // bottom row flows right-to-left
  return (
    <div className={cx("w-[210px] rounded-xl border bg-panel p-3 transition", RING[n.status], selected && "ring-2 ring-accent/60")}>
      <Handle type="target" position={rev ? Position.Right : Position.Left} className="!h-2 !w-2 !border-0 !bg-accent" />
      <div className="flex items-center gap-2.5">
        <div className="grid h-8 w-8 place-items-center rounded-lg bg-accent/15 text-accent"><Icon className="h-4 w-4" /></div>
        <div className="min-w-0 flex-1"><div className="text-sm font-semibold leading-tight">{n.label}</div><div className="truncate text-[11px] text-muted">{n.subtitle}</div></div>
        <span className={cx("h-2 w-2 rounded-full", DOT[n.status])} />
      </div>
      <div className="mt-2.5 rounded-md bg-panel2 px-2 py-1 text-xs tabular-nums text-muted">{n.metrics[0].label}: <span className="text-fg">{n.metrics[0].value}</span></div>
      <Handle type="source" position={rev ? Position.Left : Position.Right} className="!h-2 !w-2 !border-0 !bg-accent" />
    </div>
  );
}
const nodeTypes = { stage: StageNode };

function Bar({ label, pct, text }: { label: string; pct: number; text: string }) {
  return (
    <div><div className="mb-1 flex justify-between text-xs"><span className="text-muted">{label}</span><span className="tabular-nums">{text}</span></div>
      <div className="h-1.5 rounded-full bg-panel2"><div className="h-1.5 rounded-full bg-accent transition-all" style={{ width: `${Math.min(100, pct)}%` }} /></div></div>
  );
}

export default function PipelineStudio() {
  const { data: g, error, loading } = useApi<Graph>("/pipeline/graph", 3000);
  const { data: map } = useApi<EmbMap>("/pipeline/embedding-map", 15000);
  const { data: pv } = useApi<Preview>("/pipeline/chunk-preview", 15000);
  const [sel, setSel] = useState("embed");

  const nodes: Node[] = useMemo(() => (g?.nodes ?? []).map((n) => ({ id: n.id, type: "stage", position: POS[n.id], data: { node: n }, draggable: false })), [g]);
  const live = !!g?.nodes.some((n) => n.status === "active");
  const edges: Edge[] = useMemo(() => (g?.edges ?? []).map((e) => ({ id: `${e.source}-${e.target}`, source: e.source, target: e.target, animated: live, type: "smoothstep" })), [g, live]);

  if (loading && !g) return <Spinner />;
  if (!g) return <ErrorNote message={error} />;
  const node = g.nodes.find((n) => n.id === sel) ?? g.nodes[0];
  const depts = [...new Set((map?.points ?? []).map((p) => p.department))];

  return (
    <>
      <PageHeader title="Pipeline Studio" subtitle="Live view of every ETL stage. Click a node to inspect it."
        actions={<span className={cx("rounded-full px-3 py-1 text-xs font-medium", live ? "bg-accent/15 text-accent" : "bg-panel2 text-muted")}>{live ? "Processing…" : "Idle"}</span>} />
      <div className="grid gap-4 xl:grid-cols-[1fr_330px]">
        <Card className="h-[480px] overflow-hidden">
          <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView fitViewOptions={{ padding: 0.15 }} nodesConnectable={false}
            onNodeClick={(_, n) => setSel(n.id)} proOptions={{ hideAttribution: true }} minZoom={0.4}>
            <Background gap={22} /><Controls showInteractive={false} />
          </ReactFlow>
        </Card>
        <div className="flex flex-col gap-4">
          <Card>
            <CardHead title="Inspector" right={<span className="text-xs text-muted">{node.label}</span>} />
            <div className="space-y-2 p-4">
              {node.metrics.map((m) => <div key={m.label} className="flex justify-between text-sm"><span className="text-muted">{m.label}</span><span className="tabular-nums">{m.value}</span></div>)}
            </div>
          </Card>
          <Card>
            <CardHead title="System health" />
            <div className="space-y-3 p-4">
              <Bar label="CPU" pct={g.system.cpu_percent} text={`${g.system.cpu_percent}%`} />
              <Bar label="RAM" pct={g.system.ram_percent} text={`${g.system.ram_used_gb} / ${g.system.ram_total_gb} GB`} />
              <div className="flex justify-between text-sm"><span className="text-muted">Backend process</span><span className="tabular-nums">{g.system.process_mb} MB</span></div>
              <div className="flex justify-between text-sm"><span className="text-muted">Search latency (last / avg)</span>
                <span className="tabular-nums">{g.search.samples ? `${g.search.last_ms} / ${g.search.avg_ms} ms` : "no searches yet"}</span></div>
            </div>
          </Card>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHead title="Embedding map" right={<span className="text-xs text-muted">{map?.explained_variance ? `PCA · ${(100 * (map.explained_variance[0] + map.explained_variance[1])).toFixed(0)}% variance` : "PCA"}</span>} />
          {map && map.points.length ? (
            <div className="h-72 p-3">
              <ResponsiveContainer><ScatterChart>
                <CartesianGrid stroke="var(--c-line)" />
                <XAxis type="number" dataKey="x" hide /><YAxis type="number" dataKey="y" hide /><ZAxis range={[36, 36]} />
                <Tooltip {...chartTip} cursor={{ strokeDasharray: "3 3" }} formatter={(_v, _n, p) => [p.payload.filename, p.payload.department]} />
                {depts.map((dp, i) => <Scatter key={dp} name={dp} data={map.points.filter((p) => p.department === dp)} fill={PALETTE[i % PALETTE.length]} fillOpacity={0.75} />)}
              </ScatterChart></ResponsiveContainer>
            </div>
          ) : <Empty title="Not enough vectors yet" body="Ingest a few documents (at least 3 chunks) to see how your content clusters." />}
          {depts.length > 0 && <div className="flex flex-wrap gap-3 px-4 pb-3 text-xs text-muted">{depts.map((dp, i) => <span key={dp}><span className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />{dp}</span>)}</div>}
        </Card>
        <div className="flex flex-col gap-4">
          <Card>
            <CardHead title="Cosine similarity" right={<span className="text-xs text-muted">sample of stored chunks</span>} />
            {map?.similarity ? (
              <div className="overflow-x-auto p-4">
                <div className="grid gap-[3px]" style={{ gridTemplateColumns: `repeat(${map.similarity.labels.length}, minmax(22px, 1fr))` }}>
                  {map.similarity.matrix.flatMap((row, i) => row.map((v, j) => (
                    <div key={`${i}-${j}`} title={`${map.similarity!.labels[i]} × ${map.similarity!.labels[j]}: ${v}`} className="aspect-square rounded-[3px]" style={{ background: `rgba(124,92,255,${Math.max(0.06, v)})` }} />
                  )))}
                </div>
              </div>
            ) : <Empty title="No data yet" body="Appears once at least 3 chunks are stored." />}
          </Card>
          <Card>
            <CardHead title="Stored vector preview" />
            {pv?.chunk_id ? (
              <div className="space-y-2 p-4 text-xs">
                <div className="line-clamp-3 text-sm text-muted">{pv.text}</div>
                <pre className="overflow-x-auto rounded-lg bg-panel2 p-3 leading-relaxed text-fg">{`{ "id": "${pv.chunk_id}",\n  "dims": ${pv.dimensions},\n  "values": [${pv.vector_head?.join(", ")}, …],\n  "metadata": { "department": "${pv.metadata?.department}", "page": ${pv.metadata?.page_number} } }`}</pre>
              </div>
            ) : <Empty title="Nothing stored yet" body="Ingest a document to preview a real stored vector." />}
          </Card>
        </div>
      </div>
    </>
  );
}
