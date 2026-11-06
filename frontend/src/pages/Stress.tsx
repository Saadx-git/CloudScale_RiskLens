import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Async, ErrorBox, Panel } from "../components/ui";
import { api, post } from "../lib/api";
import { pct, pkr } from "../lib/format";

const SLIDERS = [
  { k: "kse100_pct", label: "KSE-100 (%)", min: -60, max: 60 },
  { k: "usdpkr_pct", label: "USD/PKR (%)", min: -30, max: 100 },
  { k: "gold_pct", label: "Gold (%)", min: -50, max: 100 },
  { k: "rate_bps", label: "Policy rate (bps)", min: -1000, max: 1000 },
];

export default function Stress() {
  const { id } = useParams();
  const [results, setResults] = useState<any[]>([]);
  const [shocks, setShocks] = useState<Record<string, number>>({ kse100_pct: 0, usdpkr_pct: 0, gold_pct: 0, rate_bps: 0 });
  const [name, setName] = useState("");
  const [prompt, setPrompt] = useState("");
  const [job, setJob] = useState<string | null>(null);
  const scen = useQuery({ queryKey: ["scenarios"], queryFn: () => api("/scenarios") });
  const add = (r: any) => setResults((x) => [r, ...x.filter((y) => y.scenario !== r.scenario)]);
  const run = useMutation({ mutationFn: (body: any) => post(`/portfolios/${id}/stress`, body), onSuccess: add });
  const whatif = useMutation({
    mutationFn: () => post(`/portfolios/${id}/whatif`, { prompt }),
    onSuccess: (r: any) => { add({ scenario: r.name, shocks: r.shocks, ...r.result, note: r.assumptions }); scen.refetch(); },
  });
  const save = useMutation({ mutationFn: () => post("/scenarios", { name, shocks }), onSuccess: () => { setName(""); scen.refetch(); } });
  const runAll = useMutation({ mutationFn: async () => setJob((await post(`/portfolios/${id}/jobs`, { type: "stress_all" })).job_id) });
  const jobQ = useQuery({ queryKey: ["job", job], enabled: !!job, queryFn: () => api(`/jobs/${job}`), refetchInterval: (q) => (["done", "failed"].includes(q.state.data?.status) ? false : 2000) });
  return (
    <div className="space-y-4 py-4">
      <div className="flex items-center justify-between"><h1 className="text-xl font-semibold">Stress tests</h1><Link className="btn-ghost" to={`/portfolios/${id}`}>Dashboard</Link></div>
      <Panel title="Preset and saved scenarios" right={<button className="btn-ghost text-xs" onClick={() => runAll.mutate()}>Run all scenarios (background job)</button>}>
        <Async q={scen}>{(rows: any[]) => (
          <div className="grid gap-2 md:grid-cols-3">{rows.map((s) => (
            <button key={s.id} className="card text-left hover:opacity-90" onClick={() => run.mutate({ scenario_id: s.id })}>
              <div className="font-medium">{s.name}</div><div className="text-xs text-ink-soft">{Object.entries(s.shocks).filter(([, v]) => v && typeof v === "number").map(([k, v]) => `${k.replace("_pct", "").replace("_bps", " bps")} ${v}`).join(", ")}</div>
            </button>))}</div>)}</Async>
        {jobQ.data && <p className="mt-3 text-sm">All-scenario job: {jobQ.data.status}</p>}
        {jobQ.data?.status === "done" && <table className="t mt-2"><thead><tr><th>Scenario</th><th>P&L</th><th>%</th></tr></thead><tbody>{jobQ.data.result.scenarios.map((s: any) => <tr key={s.scenario}><td>{s.scenario}</td><td>{pkr(s.pnl)}</td><td>{s.pnl_pct.toFixed(2)}%</td></tr>)}</tbody></table>}
      </Panel>
      <div className="grid gap-4 md:grid-cols-2">
        <Panel title="Custom scenario">
          {SLIDERS.map((s) => (
            <label key={s.k} className="mb-2 block text-sm">{s.label}: <b>{shocks[s.k]}</b>
              <input id={s.k} className="w-full" type="range" min={s.min} max={s.max} step={s.k === "rate_bps" ? 25 : 1} value={shocks[s.k]} onChange={(e) => setShocks({ ...shocks, [s.k]: Number(e.target.value) })} />
            </label>))}
          <div className="flex gap-2"><button className="btn" onClick={() => run.mutate({ shocks })}>Run</button>
            <input id="scenario-name" className="input" placeholder="Name to save" value={name} onChange={(e) => setName(e.target.value)} />
            <button className="btn-ghost" disabled={!name} onClick={() => save.mutate()}>Save</button></div>
        </Panel>
        <Panel title="Ask in plain language (AI)">
          <textarea id="whatif" className="input" rows={3} maxLength={500} placeholder="e.g. Rupee falls 25% and KSE drops 10%" value={prompt} onChange={(e) => setPrompt(e.target.value)} />
          <button className="btn mt-2" disabled={whatif.isPending || prompt.length < 3} onClick={() => whatif.mutate()}>{whatif.isPending ? "Model warming up..." : "Run what-if"}</button>
          {whatif.error && <div className="mt-2"><ErrorBox error={whatif.error} /></div>}
        </Panel>
      </div>
      {(run.error) && <ErrorBox error={run.error} />}
      {results.length > 0 && (
        <Panel title="Comparison">
          <table className="t"><thead><tr><th>Scenario</th><th>P&L</th><th>% of value</th><th>Worst holding</th></tr></thead>
            <tbody>{results.map((r) => { const w = Object.entries(r.by_asset).sort((a: any, b: any) => a[1].pnl - b[1].pnl)[0] as any; return (
              <tr key={r.scenario}><td>{r.scenario}{r.note && <div className="text-xs text-ink-soft">{r.note}</div>}</td><td className={r.pnl < 0 ? "text-red-600" : "text-emerald-600"}>{pkr(r.pnl)}</td><td>{pct(r.pnl_pct / 100, 2)}</td><td>{w?.[0]} {pkr(w?.[1].pnl)}</td></tr>); })}</tbody></table>
        </Panel>)}
    </div>
  );
}
