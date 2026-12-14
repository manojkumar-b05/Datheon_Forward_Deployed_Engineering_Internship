import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button, Card, CardHead, Empty, ErrorNote, PageHeader, Spinner, Stat, StatusBadge, Td, Th, TierBadge, chartTip } from "../components/ui";
import { useApi } from "../lib/api";
import type { Dashboard } from "../lib/types";
import { PALETTE, fmtDate, fmtNum } from "../lib/utils";

export default function Overview() {
  const { data: d, error, loading } = useApi<Dashboard>("/analytics/dashboard", 5000);
  if (loading && !d) return <Spinner />;
  if (!d) return <ErrorNote message={error} />;
  const t = d.totals;
  const empty = t.documents === 0;
  return (
    <>
      <PageHeader title="Overview" subtitle="Pipeline health and vector store at a glance"
        actions={<Link to="/ingestion"><Button variant="primary">Upload documents</Button></Link>} />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-6">
        <Stat label="Documents" value={fmtNum(t.documents)} hint={`${t.completed} completed`} />
        <Stat label="Chunks" value={fmtNum(t.chunks)} />
        <Stat label="Embeddings stored" value={fmtNum(d.vector_db.vectors)} hint={`${d.vector_db.embedding_dim}-d · ${d.vector_db.distance_metric}`} />
        <Stat label="Avg docs / second" value={t.avg_docs_per_second ? fmtNum(t.avg_docs_per_second, 2) : "-"} hint="from stored ingestions" />
        <Stat label="Failed" value={fmtNum(t.failed)} tone={t.failed ? "bad" : undefined} hint={t.failed ? "see Monitoring" : "none"} />
        <Stat label="In progress" value={fmtNum(t.in_progress)} />
      </div>
      {empty ? (
        <Card className="mt-4"><Empty title="Your pipeline is empty" body="Upload a PDF, CSV or Markdown file to light up the dashboard. Every number here comes from real ingestions." action={<Link to="/ingestion"><Button variant="primary">Go to Ingestion</Button></Link>} /></Card>
      ) : (
        <>
          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHead title="Ingestion timeline" />
              <div className="h-64 p-3">
                <ResponsiveContainer><BarChart data={d.ingestion_timeline}>
                  <CartesianGrid stroke="var(--c-line)" vertical={false} />
                  <XAxis dataKey="day" tick={{ fill: "var(--c-muted)", fontSize: 11 }} tickLine={false} axisLine={false} />
                  <YAxis allowDecimals={false} tick={{ fill: "var(--c-muted)", fontSize: 11 }} tickLine={false} axisLine={false} width={32} />
                  <Tooltip {...chartTip} />
                  <Bar dataKey="documents" name="Documents" fill="#7c5cff" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="chunks" name="Chunks" fill="#f5a524" radius={[4, 4, 0, 0]} />
                </BarChart></ResponsiveContainer>
              </div>
            </Card>
            <Card>
              <CardHead title="By department" />
              <div className="h-64 p-3">
                <ResponsiveContainer><PieChart>
                  <Pie data={d.by_department} dataKey="count" nameKey="key" innerRadius={52} outerRadius={84} paddingAngle={2} stroke="none">
                    {d.by_department.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                  </Pie>
                  <Tooltip {...chartTip} />
                </PieChart></ResponsiveContainer>
              </div>
              <div className="flex flex-wrap gap-x-3 gap-y-1 px-4 pb-3 text-xs text-muted">
                {d.by_department.map((x, i) => <span key={x.key}><span className="mr-1 inline-block h-2 w-2 rounded-full" style={{ background: PALETTE[i % PALETTE.length] }} />{x.key} ({x.count})</span>)}
              </div>
            </Card>
          </div>
          <Card className="mt-4 overflow-x-auto">
            <CardHead title="Recent activity" />
            <table className="w-full min-w-[680px]"><thead><tr><Th>File</Th><Th>Department</Th><Th>Tier</Th><Th>Chunks</Th><Th>Time</Th><Th>Status</Th><Th>When</Th></tr></thead>
              <tbody>{d.recent_activity.map((r) => (
                <tr key={r.document_id} className="border-t border-line">
                  <Td className="max-w-[240px] truncate">{r.filename}</Td><Td className="capitalize">{r.department}</Td><Td><TierBadge tier={r.access_tier} /></Td>
                  <Td>{r.chunk_count}</Td><Td>{r.total_seconds ? `${r.total_seconds.toFixed(2)} s` : "-"}</Td>
                  <Td><StatusBadge status={r.status} /></Td><Td className="text-muted">{fmtDate(r.ingestion_timestamp)}</Td>
                </tr>))}</tbody></table>
          </Card>
        </>
      )}
    </>
  );
}
