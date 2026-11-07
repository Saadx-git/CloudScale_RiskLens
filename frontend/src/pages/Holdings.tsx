import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Async, Button, ErrorBox, PageHeader, Panel, ScrollSlide, Table } from "../components/ui";
import { api, put, post } from "../lib/api";

interface Row { ticker: string; quantity: string; avg_cost: string }

export default function Holdings() {
  const { id } = useParams();
  const qc = useQueryClient();
  const [rows, setRows] = useState<Row[]>([]);
  const [job, setJob] = useState<string | null>(null);
  const pf = useQuery({ queryKey: ["pf", id], queryFn: () => api(`/portfolios/${id}`) });
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => api("/assets") });
  useEffect(() => {
    if (pf.data) setRows(pf.data.holdings.map((h: any) => ({ ticker: h.ticker, quantity: String(h.quantity), avg_cost: h.avg_cost ?? "" })));
  }, [pf.data]);
  const save = useMutation({
    mutationFn: () => put(`/portfolios/${id}/holdings`, rows.filter((r) => r.ticker).map((r) => ({ ticker: r.ticker.toUpperCase(), quantity: Number(r.quantity), avg_cost: r.avg_cost === "" ? null : Number(r.avg_cost) }))),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["pf", id] }),
  });
  const set = (i: number, k: keyof Row, v: string) => setRows(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)));

  const upload = useMutation({
    mutationFn: async (file: File) => {
      const u = await post(`/portfolios/${id}/uploads`);
      const r = await fetch(u.url, { method: "PUT", headers: u.headers, body: file });
      if (!r.ok) throw new Error("Upload failed");
      setJob(String(u.job_id));
    },
  });
  const jobQ = useQuery({
    queryKey: ["job", job], enabled: !!job, queryFn: () => api(`/jobs/${job}`),
    refetchInterval: (q) => (["done", "failed"].includes(q.state.data?.status) ? false : 2000),
  });
  useEffect(() => { if (jobQ.data?.status === "done") qc.invalidateQueries({ queryKey: ["pf", id] }); }, [jobQ.data?.status]);

  const sample = () => {
    const blob = new Blob(["ticker,quantity,avg_cost\nHBL,100,120.5\nOGDC,200,95\nLUCK,50,700\nGOLD,1,500000\n"], { type: "text/csv" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "holdings-sample.csv"; a.click();
  };
  return (
    <div className="space-y-4">
      <PageHeader title="Holdings" right={<Link className="btn-ghost" to={`/portfolios/${id}`}>View risk dashboard</Link>} />
      <ScrollSlide from="left">
      <Panel title="Edit holdings" right={<Button variant="ghost" className="!py-1 text-xs" onClick={() => setRows([...rows, { ticker: "", quantity: "", avg_cost: "" }])}>Add row</Button>}>
        <Async q={pf}>{() => (
          <>
            <datalist id="tickers">{assets.data?.map((a: any) => <option key={a.ticker} value={a.ticker}>{a.name}</option>)}</datalist>
            <Table left maxH="32rem"><thead><tr><th>Ticker</th><th>Quantity</th><th>Avg cost (Rs)</th><th /></tr></thead>
              <tbody>{rows.map((r, i) => (
                <tr key={i}>
                  <td><input className="input !min-w-[7rem] num" list="tickers" aria-label="Ticker" value={r.ticker} onChange={(e) => set(i, "ticker", e.target.value)} /></td>
                  <td><input className="input !min-w-[7rem] num" type="number" min="0" aria-label="Quantity" value={r.quantity} onChange={(e) => set(i, "quantity", e.target.value)} /></td>
                  <td><input className="input !min-w-[7rem] num" type="number" min="0" aria-label="Average cost" value={r.avg_cost} onChange={(e) => set(i, "avg_cost", e.target.value)} /></td>
                  <td><Button variant="danger" className="!py-1.5" aria-label={`Remove row ${i + 1}`} onClick={() => setRows(rows.filter((_, j) => j !== i))}>Remove</Button></td>
                </tr>))}</tbody></Table>
            <div className="mt-3 flex items-center gap-3"><Button onClick={() => save.mutate()} disabled={save.isPending}>Save holdings</Button>{save.isSuccess && <span className="text-sm text-up">Saved</span>}</div>
            {save.error && <div className="mt-2"><ErrorBox error={save.error} /></div>}
          </>)}</Async>
      </Panel>
      </ScrollSlide>
      <ScrollSlide from="right">
      <Panel title="Import from CSV" right={<Button variant="ghost" className="!py-1 text-xs" onClick={sample}>Download sample</Button>}>
        <p className="mb-3 text-sm text-ink-soft">Columns: ticker, quantity, avg_cost. Up to 100 rows; replaces the holdings above.</p>
        <input id="csv-file" type="file" accept=".csv,text/csv" onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])} />
        {upload.error && <div className="mt-2"><ErrorBox error={upload.error} /></div>}
        {jobQ.data && <p className="mt-2 text-sm text-ink">Import {jobQ.data.status}{jobQ.data.status === "failed" && `: ${jobQ.data.result?.errors?.join("; ") ?? jobQ.data.error}`}{jobQ.data.status === "done" && ` (${jobQ.data.result?.imported} holdings)`}</p>}
      </Panel>
      </ScrollSlide>
    </div>
  );
}
