import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Async, Button, EmptyState, ErrorBox, PageHeader, Panel, Table } from "../components/ui";
import { api, post } from "../lib/api";

export default function Admin() {
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [msg, setMsg] = useState("");
  const runs = useQuery({ queryKey: ["ingest-runs"], queryFn: () => api("/admin/ingest-runs") });
  const upload = useMutation({
    mutationFn: async (file: File) => {
      const u = await post("/admin/prices/uploads", { date });
      const r = await fetch(u.url, { method: "PUT", headers: u.headers, body: file });
      if (!r.ok) throw new Error("Upload failed");
      setMsg(`Uploaded ${u.key}. Ingest runs in a few seconds.`);
      setTimeout(() => runs.refetch(), 6000);
    },
  });
  return (
    <div className="space-y-4">
      <PageHeader title="Admin: price data" sub="Upload prices manually if the scraper breaks." />
      <Panel title="Upload a prices CSV (fallback if the scraper breaks)">
        <p className="num mb-3 text-sm text-ink-soft">Header: date,ticker,open,high,low,close,volume. One file per day.</p>
        <div className="flex flex-wrap items-center gap-3"><input id="admin-date" className="input !w-44" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          <input id="admin-file" type="file" accept=".csv,text/csv" onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])} /></div>
        {msg && <p className="mt-2 text-sm text-up">{msg}</p>}{upload.error && <ErrorBox error={upload.error} />}
      </Panel>
      <Panel title="Last 30 ingest runs" right={<Button variant="ghost" className="!py-1 text-xs" onClick={() => runs.refetch()}>Refresh</Button>}>
        <Async q={runs}>{(rows: any[]) => rows.length === 0 ? <EmptyState title="No ingest runs yet">Runs appear here after the next price load.</EmptyState> : <Table left><thead><tr><th>When</th><th>Source</th><th>Date</th><th>Status</th><th>Inserted</th><th>Rejected</th><th>File</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.id}><td>{new Date(r.created_at).toLocaleString()}</td><td>{r.source}</td><td>{r.price_date}</td><td>{r.status}</td><td>{r.rows_inserted}</td><td>{r.rows_rejected}</td><td className="max-w-[16rem] truncate">{r.s3_key}</td></tr>)}</tbody></Table>}</Async>
      </Panel>
    </div>
  );
}
