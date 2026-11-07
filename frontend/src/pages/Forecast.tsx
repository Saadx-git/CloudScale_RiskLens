import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Fan } from "../components/charts";
import { Async, Disclaimer, Panel } from "../components/ui";
import { api } from "../lib/api";
import { num } from "../lib/format";

export default function Forecast() {
  const { id } = useParams();
  const [h, setH] = useState(21);
  const fc = useQuery({ queryKey: ["forecast", id, h], queryFn: () => api(`/portfolios/${id}/forecast?horizon=${h}`), retry: false });
  const ev = useQuery({ queryKey: ["eval"], queryFn: () => api("/forecasts/evaluation"), retry: false });
  return (
    <div className="space-y-4 py-4">
      <div className="flex items-center justify-between"><h1 className="text-xl font-semibold">Price forecast</h1>
        <div className="flex gap-2">{[5, 21].map((x) => <button key={x} className={x === h ? "btn" : "btn-ghost"} onClick={() => setH(x)}>{x} days</button>)}<Link className="btn-ghost" to={`/portfolios/${id}`}>Dashboard</Link></div></div>
      <Panel title={`Per-holding range, ${h} trading days ahead`}>
        <Async q={fc}>{(d: any) => (
          <table className="t"><thead><tr><th>Stock</th><th>Last</th><th>Low (P10)</th><th>Likely (P50)</th><th>High (P90)</th><th>Likely vs today</th></tr></thead>
            <tbody>{d.holdings.map((x: any) => <tr key={x.ticker}><td>{x.ticker}</td><td>{num(x.last)}</td><td>{num(x.p10)}</td><td>{num(x.p50)}</td><td>{num(x.p90)}</td><td>{num((x.p50 / x.last - 1) * 100, 1)}%</td></tr>)}</tbody></table>)}</Async>
      </Panel>
      <Panel title="Portfolio value range (approximation)">
        <p className="mb-2 text-xs text-ink-soft dark:text-slate-400">Approximation: median = sum of quantity x likely price; the band comes from portfolio volatility scaled by the model's validation error percentiles, not from a separate portfolio model.</p>
        <Async q={fc}>{(d: any) => d.fan ? <Fan data={[{ x: "today", p10: d.fan.today, p50: d.fan.today, p90: d.fan.today }, { x: `+${h}d`, p10: d.fan.p10, p50: d.fan.p50, p90: d.fan.p90 }]} /> : <p className="text-sm">No fan available.</p>}</Async>
      </Panel>
      <Panel title="How good is the model?">
        <p className="mb-2 text-xs text-ink-soft dark:text-slate-400">Measured on data the model never saw. Lower MAE is better; band coverage should be near 80%.</p>
        <Async q={ev}>{(e: any) => <table className="t"><thead><tr><th>Horizon</th><th>Model MAE</th><th>"No change" MAE</th><th>"Average drift" MAE</th><th>Direction right</th><th>Band coverage</th></tr></thead>
          <tbody>{Object.entries(e.metrics.horizons ?? {}).map(([k, m]: any) => <tr key={k}><td>{k} days</td><td>{num(m.mae, 4)}</td><td>{num(m.baseline_zero_mae, 4)}</td><td>{num(m.baseline_mean_mae, 4)}</td><td>{num(m.direction_accuracy * 100, 0)}%</td><td>{num(m.band_coverage * 100, 0)}%</td></tr>)}</tbody></table>}</Async>
      </Panel>
      <Disclaimer />
    </div>
  );
}
