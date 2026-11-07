import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Fan, GroupBars, RangeBar } from "../components/charts";
import { Async, Badge, Disclaimer, PageHeader, Panel, ScrollSlide, StatTile, Table, Tabs } from "../components/ui";
import { api } from "../lib/api";
import { num, pct, pkr } from "../lib/format";

const chg = (a: number, b: number) => (a / b - 1) * 100;
const tone = (v: number) => (v >= 0 ? "text-up" : "text-down");
const sg = (v: number, d = 1) => `${v >= 0 ? "+" : ""}${v.toFixed(d)}%`;

/** Plain-English reading of one horizon's metrics; honest when the model does not beat "no change". */
function verdict(m: any) {
  const r = m.mae_vs_zero ?? m.mae / m.baseline_zero_mae;
  const cov = m.band_coverage * 100;
  const acc = Math.abs(r - 1) < 0.03 ? "about as accurate as simply assuming no change" : r < 1 ? `slightly more accurate than assuming no change (${((1 - r) * 100).toFixed(1)}% lower error)` : `slightly less accurate than assuming no change (${((r - 1) * 100).toFixed(1)}% higher error)`;
  const band = Math.abs(cov - 80) <= 5 ? "close to the 80% target" : cov > 80 ? "above the 80% target, so the bands are a little wide (cautious)" : "below the 80% target, so the bands are a little narrow";
  return `Point forecast is ${acc}. Direction was right ${(m.direction_accuracy * 100).toFixed(0)}% of the time (50% is a coin flip). The P10-P90 band held the real price ${cov.toFixed(0)}% of the time, ${band}. Treat the range as the useful output, not the single number.`;
}

export default function Forecast() {
  const { id } = useParams();
  const [h, setH] = useState(21);
  const fc = useQuery({ queryKey: ["forecast", id, h], queryFn: () => api(`/portfolios/${id}/forecast?horizon=${h}`), retry: false });
  const ev = useQuery({ queryKey: ["eval"], queryFn: () => api("/forecasts/evaluation"), retry: false });
  return (
    <div className="space-y-4">
      <PageHeader title="Price forecast" sub={fc.data && <>Model run as of {fc.data.as_of}</>} right={<><Tabs label="Forecast horizon" tabs={[{ id: 5, label: "5 days" }, { id: 21, label: "21 days" }]} value={h} onChange={setH} /><Link className="btn-ghost" to={`/portfolios/${id}`}>Dashboard</Link></>} />

      <ScrollSlide from="left"><Panel title="How to read this">
        <div className="grid gap-3 text-sm text-ink-soft md:grid-cols-3">
          <p><b className="text-down">Low (P10)</b>: the model expects the price to land below this only 1 time in 10.</p>
          <p><b className="text-brand">Likely (P50)</b>: the middle estimate. Half the outcomes are expected above it, half below.</p>
          <p><b className="text-sky-300">High (P90)</b>: the price should land above this only 1 time in 10. Between Low and High is the 80% range.</p>
        </div>
        <p className="mt-2 text-xs text-ink-soft">Horizons are trading days, not calendar days. The Likely price is a central estimate, not a promise.</p>
      </Panel></ScrollSlide>

      <Async q={fc} rows={5}>{(d: any) => {
        const fan = d.fan;
        const both = [5, 21].map((k) => ({ k, rows: (d.horizons?.[k]?.holdings ?? []) as any[] }));
        const cmp = (both[0].rows.length ? both[0].rows : d.holdings).map((x: any) => {
          const y = both[1].rows.find((r) => r.ticker === x.ticker);
          return { t: x.ticker, d5: chg(x.p50, x.last), d21: y ? chg(y.p50, y.last) : null, lo5: chg(x.p10, x.last), hi5: chg(x.p90, x.last), lo21: y ? chg(y.p10, y.last) : null, hi21: y ? chg(y.p90, y.last) : null };
        });
        const rows = d.holdings.map((x: any) => ({ ...x, exp: chg(x.p50, x.last), down: chg(x.p10, x.last), up: chg(x.p90, x.last), width: ((x.p90 - x.p10) / x.last) * 100 }));
        return (<>
          {fan && (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatTile label="Value today" value={fan.today} format={pkr} />
              <StatTile delay={0.05} label={`Low (P10), +${h}d`} value={fan.p10} format={pkr} tone="down" sub={sg(chg(fan.p10, fan.today)) + " vs today"} />
              <StatTile delay={0.1} label={`Likely (P50), +${h}d`} value={fan.p50} format={pkr} tone="brand" sub={sg(chg(fan.p50, fan.today)) + " vs today"} />
              <StatTile delay={0.15} label={`High (P90), +${h}d`} value={fan.p90} format={pkr} tone="up" sub={sg(chg(fan.p90, fan.today)) + " vs today"} />
            </div>)}

          <ScrollSlide from="left"><Panel title={`Portfolio value range, ${h} trading days ahead`}>
            <p className="mb-2 text-xs text-ink-soft">{d.fan_note ?? "Approximation: median = sum of quantity x likely price; the band comes from portfolio volatility scaled by validation percentiles."}</p>
            {fan ? <Fan height={360} data={[{ x: "today", p10: fan.today, p50: fan.today, p90: fan.today }, { x: `+${h}d`, p10: fan.p10, p50: fan.p50, p90: fan.p90 }]} /> : <p className="text-sm">No fan available.</p>}
            {fan && <p className="mt-2 text-sm text-ink-soft">Band width: <b className="num text-ink">{pkr(fan.p90 - fan.p10)}</b> ({pct((fan.p90 - fan.p10) / fan.today)} of today's value).</p>}
          </Panel></ScrollSlide>

          <ScrollSlide from="right"><Panel title={`Per-holding detail, ${h} trading days ahead`} right={<Badge tone="brand">{rows.length} holdings</Badge>}>
            <Table><thead><tr><th>Stock</th><th>Last</th><th>Low (P10)</th><th>Likely (P50)</th><th>High (P90)</th><th>Expected</th><th>Downside</th><th>Upside</th><th>Band width</th><th>Range</th></tr></thead>
              <tbody>{rows.map((x: any) => (
                <tr key={x.ticker}><td>{x.ticker}</td><td>{num(x.last)}</td><td>{num(x.p10)}</td><td>{num(x.p50)}</td><td>{num(x.p90)}</td>
                  <td className={tone(x.exp)}>{sg(x.exp)}</td><td className="text-down">{sg(x.down)}</td><td className="text-up">{sg(x.up)}</td><td>{x.width.toFixed(1)}%</td>
                  <td className="min-w-[140px]"><RangeBar lo={x.p10} mid={x.p50} hi={x.p90} mark={x.last} markLabel="Last price" /></td></tr>))}</tbody></Table>
            <p className="mt-2 text-xs text-ink-soft">Range bar: shaded = Low to High, teal tick = Likely, marker = last price (green if inside the range).</p>
          </Panel></ScrollSlide>

          <ScrollSlide from="left"><Panel title="5-day vs 21-day outlook per holding">
            <GroupBars data={cmp} x="t" height={340} series={[{ key: "d5", name: "Likely change, 5d", color: "#38bdf8" }, { key: "d21", name: "Likely change, 21d", color: "#2fc0a6" }, { key: "lo21", name: "Downside (P10), 21d", color: "#f87171" }, { key: "hi21", name: "Upside (P90), 21d", color: "#a78bfa" }]} />
            <p className="mt-2 text-xs text-ink-soft">Longer horizons widen the range: the gap between downside and upside grows with time.</p>
          </Panel></ScrollSlide>
        </>);
      }}</Async>

      <ScrollSlide from="right"><Panel title="Model card">
        <Async q={ev} rows={4}>{(e: any) => {
          const c = e.metrics?.chosen ?? {}, hz = e.metrics?.horizons ?? {};
          const cmpRows = (e.metrics?.comparison ?? []).filter((v: any) => v.horizons?.["21"]?.mae_vs_zero != null)
            .sort((a: any, b: any) => a.horizons["21"].mae_vs_zero - b.horizons["21"].mae_vs_zero).slice(0, 8)
            .map((v: any) => ({ v: String(v.variant).replace(/\|/g, " "), r5: v.horizons["5"]?.mae_vs_zero, r21: v.horizons["21"].mae_vs_zero }));
          return (<div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <div><div className="label">Model version</div><div className="num font-semibold">{e.model_version ?? e.metrics?.model_version ?? "-"}</div></div>
              <div><div className="label">Training window</div><div className="num font-semibold">{c.window_days ? `${c.window_days} trading days` : "-"}</div></div>
              <div><div className="label">Feature set / shrink</div><div className="num font-semibold">{c.feature_set ?? "-"} / {c.shrink != null ? num(c.shrink, 2) : "-"}</div></div>
              <div><div className="label">Validation period</div><div className="num text-sm font-semibold">{e.validation ? `${e.validation.start} to ${e.validation.end}` : "-"}</div></div>
            </div>
            {e.metrics?.method && <p className="text-sm text-ink-soft"><b className="text-ink">Walk-forward method.</b> {e.metrics.method}. Every score below comes from months the model had not seen when it was trained.</p>}
            <Table><thead><tr><th>Horizon</th><th>Samples</th><th>Model MAE</th><th>"No change" MAE</th><th>"Average drift" MAE</th><th>Error vs no-change</th><th>Direction right</th><th>Band coverage (target 80%)</th></tr></thead>
              <tbody>{Object.entries(hz).map(([k, m]: any) => { const r = m.mae_vs_zero ?? m.mae / m.baseline_zero_mae; return (
                <tr key={k}><td>{k} days</td><td>{m.n ?? "-"}</td><td>{num(m.mae, 4)}</td><td>{num(m.baseline_zero_mae, 4)}</td><td>{num(m.baseline_mean_mae, 4)}</td>
                  <td className={r < 1 ? "text-up" : "text-warn"}>{num(r, 3)}x</td><td>{num(m.direction_accuracy * 100, 0)}%</td>
                  <td className={Math.abs(m.band_coverage * 100 - 80) <= 5 ? "text-up" : "text-warn"}>{num(m.band_coverage * 100, 0)}%</td></tr>); })}</tbody></Table>
            <div className="grid gap-3 md:grid-cols-2">{Object.entries(hz).map(([k, m]: any) => <p key={k} className="rounded-lg border border-line p-3 text-sm text-ink-soft"><b className="text-ink">{k}-day: </b>{verdict(m)}</p>)}</div>
            {cmpRows.length > 0 && <div>
              <h3 className="mb-1 text-sm font-semibold">Top model variants: error relative to "no change" (below 1.0 beats it)</h3>
              <GroupBars data={cmpRows} x="v" unit="x" height={300} series={[{ key: "r5", name: "5 days", color: "#38bdf8" }, { key: "r21", name: "21 days", color: "#2fc0a6" }]} />
            </div>}
          </div>);
        }}</Async>
      </Panel></ScrollSlide>
      <Disclaimer />
    </div>
  );
}
