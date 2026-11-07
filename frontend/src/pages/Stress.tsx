import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Async, Badge, Button, ErrorBox, PageHeader, Panel, ScrollSlide, Table } from "../components/ui";
import { api, post } from "../lib/api";
import { GroupBars } from "../components/charts";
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
    <div className="space-y-4">
      <PageHeader title="Stress tests" sub="See the rupee loss when markets move against you." right={<Link className="btn-ghost" to={`/portfolios/${id}`}>Dashboard</Link>} />
      <ScrollSlide from="left"><Panel title="Preset and saved scenarios" right={<Button variant="ghost" className="!py-1 text-xs" onClick={() => runAll.mutate()}>Run all scenarios (background job)</Button>}>
        <Async q={scen}>{(rows: any[]) => (
          <div className="grid gap-2 md:grid-cols-3">{rows.map((s) => (
            <button key={s.id} className="card text-left transition hover:-translate-y-0.5 hover:border-brand hover:shadow-[0_0_24px_-6px_rgba(47,192,166,.5)]" onClick={() => run.mutate({ scenario_id: s.id })}>
              <div className="font-medium">{s.name}</div><div className="num mt-1 text-xs text-ink-soft">{Object.entries(s.shocks).filter(([, v]) => v && typeof v === "number").map(([k, v]) => `${k.replace("_pct", "").replace("_bps", " bps")} ${v}`).join(", ")}</div>
            </button>))}</div>)}</Async>
        {jobQ.data && <p className="mt-3 text-sm text-ink-soft" role="status">All-scenario job: <Badge tone={jobQ.data.status === "done" ? "up" : jobQ.data.status === "failed" ? "down" : "warn"}>{jobQ.data.status}</Badge></p>}
        {jobQ.data?.status === "done" && <div className="mt-2"><Table><thead><tr><th>Scenario</th><th>P&L</th><th>%</th></tr></thead><tbody>{jobQ.data.result.scenarios.map((s: any) => <tr key={s.scenario}><td>{s.scenario}</td><td className={s.pnl < 0 ? "text-down" : "text-up"}>{pkr(s.pnl)}</td><td className={s.pnl < 0 ? "text-down" : "text-up"}>{s.pnl_pct.toFixed(2)}%</td></tr>)}</tbody></Table></div>}
      </Panel></ScrollSlide>
      <div className="grid gap-4 md:grid-cols-2">
        <ScrollSlide from="left"><Panel title="Custom scenario">
          {SLIDERS.map((s) => (
            <label key={s.k} className="mb-3 block text-sm text-ink-soft">{s.label}: <b className="num text-ink">{shocks[s.k]}</b>
              <input id={s.k} className="w-full" type="range" min={s.min} max={s.max} step={s.k === "rate_bps" ? 25 : 1} value={shocks[s.k]} onChange={(e) => setShocks({ ...shocks, [s.k]: Number(e.target.value) })} />
            </label>))}
          <div className="flex flex-wrap gap-2"><Button onClick={() => run.mutate({ shocks })}>Run</Button>
            <input id="scenario-name" className="input !w-auto min-w-0 flex-1" placeholder="Name to save" value={name} onChange={(e) => setName(e.target.value)} />
            <Button variant="ghost" disabled={!name} onClick={() => save.mutate()}>Save</Button></div>
        </Panel></ScrollSlide>
        <ScrollSlide from="right"><Panel title="Ask in plain language (AI)">
          <textarea id="whatif" className="input" rows={3} maxLength={500} placeholder="e.g. Rupee falls 25% and KSE drops 10%" value={prompt} onChange={(e) => setPrompt(e.target.value)} />
          <Button className="mt-2" disabled={whatif.isPending || prompt.length < 3} onClick={() => whatif.mutate()}>{whatif.isPending ? "Model warming up..." : "Run what-if"}</Button>
          {whatif.error && <div className="mt-2"><ErrorBox error={whatif.error} /></div>}
        </Panel></ScrollSlide>
      </div>
      {(run.error) && <ErrorBox error={run.error} />}
      {results.length > 0 && (
        <ScrollSlide from="left"><Panel title="Comparison">
          <Table><thead><tr><th>Scenario</th><th>P&L</th><th>% of value</th><th>Worst holding</th></tr></thead>
            <tbody>{results.map((r) => { const w = Object.entries(r.by_asset).sort((a: any, b: any) => a[1].pnl - b[1].pnl)[0] as any; return (
              <tr key={r.scenario}><td>{r.scenario}{r.note && <div className="max-w-xs whitespace-normal text-xs text-ink-soft">{r.note}</div>}</td><td className={r.pnl < 0 ? "text-down" : "text-up"}>{pkr(r.pnl)}</td><td>{pct(r.pnl_pct / 100, 2)}</td><td>{w?.[0]} {pkr(w?.[1].pnl)}</td></tr>); })}</tbody></Table>
        </Panel></ScrollSlide>)}
      {results.map((r, i) => {
        const rows = Object.entries(r.by_asset).map(([t, v]: any) => ({ t, ...v })).sort((a, b) => a.pnl - b.pnl);
        const chart = rows.map((x) => ({ t: x.t, impact: x.shock_pct }));
        const tone = r.pnl < 0 ? "text-down" : "text-up";
        return (
          <ScrollSlide key={r.scenario} from={i % 2 ? "right" : "left"}>
            <Panel title={r.scenario} right={<Badge tone={r.pnl < 0 ? "down" : "up"}>{r.pnl < 0 ? "loss" : "gain"}</Badge>}>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                <div><div className="label">Portfolio P&L</div><div className={`num text-xl font-semibold ${tone}`}>{pkr(r.pnl)}</div></div>
                <div><div className="label">% of value</div><div className={`num text-xl font-semibold ${tone}`}>{pct(r.pnl_pct / 100, 2)}</div></div>
                <div><div className="label">Worst holding</div><div className="num text-xl font-semibold">{rows[0]?.t} <span className="text-down">{pkr(rows[0]?.pnl)}</span></div></div>
                <div><div className="label">Shocks applied</div><div className="num text-xs text-ink-soft">{Object.entries(r.shocks ?? {}).filter(([, v]) => v).map(([k, v]) => `${k.replace("_pct", "").replace("_bps", " bps")} ${v}`).join(", ") || "none"}</div></div>
              </div>
              {r.note && <p className="mt-2 text-xs text-ink-soft">{r.note}</p>}
              <div className="mt-4 grid gap-4 lg:grid-cols-2">
                <GroupBars data={chart} x="t" series={[{ key: "impact", name: "Price move", color: "#f87171" }]} height={280} />
                <Table maxH="18rem"><thead><tr><th>Holding</th><th>Value</th><th>Move</th><th>P&L</th></tr></thead>
                  <tbody>{rows.map((x) => <tr key={x.t}><td>{x.t}</td><td>{pkr(x.value)}</td><td className={x.shock_pct < 0 ? "text-down" : "text-up"}>{x.shock_pct.toFixed(2)}%</td><td className={x.pnl < 0 ? "text-down" : "text-up"}>{pkr(x.pnl)}</td></tr>)}</tbody></Table>
              </div>
            </Panel>
          </ScrollSlide>);
      })}
    </div>
  );
}
