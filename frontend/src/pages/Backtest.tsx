import { useMutation, useQuery } from "@tanstack/react-query";
import { ReactNode, useState } from "react";
import { GroupBars, RangeBar } from "../components/charts";
import { Async, Badge, Button, Disclaimer, ErrorBox, PageHeader, Panel, ScrollSlide, StatTile, Table } from "../components/ui";
import { api } from "../lib/api";
import { num } from "../lib/format";

const How = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="group mb-3 rounded-lg border border-line bg-surface/60 px-3 py-2 text-sm text-ink-soft">
    <summary className="cursor-pointer select-none font-medium text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand">{title}</summary>
    <div className="mt-2 space-y-2 leading-relaxed">{children}</div>
  </details>
);

type Run = { at: string; ticker: string; date: string; hits: Record<string, boolean | null>; err: Record<string, number | null> };

export default function Backtest() {
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => api("/assets") });
  const pfs = useQuery({ queryKey: ["portfolios"], queryFn: () => api("/portfolios") });
  const [ticker, setTicker] = useState("HBL");
  const [date, setDate] = useState("");
  const [history, setHistory] = useState<Run[]>([]);
  const ev = useQuery({ queryKey: ["eval"], queryFn: () => api("/forecasts/evaluation"), retry: false });
  const vp = ev.data?.validation;
  const [pid, setPid] = useState("");
  const bt = useMutation({
    mutationFn: (t: string) => api(`/forecasts/backtest?series=${t}&date=${date}`),
    onSuccess: (d: any, t) => setHistory((h) => [{
      at: new Date().toLocaleTimeString(), ticker: t, date,
      hits: Object.fromEntries(Object.entries(d.forecasts).map(([k, f]: any) => [k, f.realized == null ? null : f.realized >= f.p10 && f.realized <= f.p90])),
      err: Object.fromEntries(Object.entries(d.forecasts).map(([k, f]: any) => [k, f.realized == null ? null : (f.realized / f.p50 - 1) * 100])),
    }, ...h].slice(0, 20)),
  });
  const runFor = (t: string) => { setTicker(t); if (date) bt.mutate(t); };
  const vb = useQuery({ queryKey: ["varbt", pid], enabled: !!pid, queryFn: () => api(`/portfolios/${pid}/var-backtest`) });
  const yn = (v: boolean | null) => (v == null ? <Badge>unknown</Badge> : v ? <Badge tone="up">hit</Badge> : <Badge tone="down">miss</Badge>);
  return (
    <div className="space-y-4">
      <PageHeader title="Backtest" sub="Check forecasts and VaR against what actually happened." />

      <ScrollSlide from="left"><Panel title="Time travel: forecast at a past date vs what happened">
        <How title="How it works">
          <p>1. You pick a stock and a past date. The server rebuilds the model's input features using only prices known on or before that date.</p>
          <p>2. It calls the live SageMaker forecast endpoint with those features and gets Low (P10), Likely (P50) and High (P90) prices for 5 and 21 trading days ahead.</p>
          <p>3. It then looks up the real price 5 and 21 trading days after that date. A "hit" means the real price landed inside P10 to P90. About 8 in 10 should.</p>
          <p>4. Only dates inside the validation period are allowed{vp ? ` (${vp.start} to ${vp.end})` : ""}. The model was never trained on those months, so the comparison is out-of-sample. Earlier dates would be flattering because the model had already seen those prices.</p>
        </How>
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm text-ink-soft">Stock<select id="bt-ticker" className="input mt-1" value={ticker} onChange={(e) => setTicker(e.target.value)}>{assets.data?.map((a: any) => <option key={a.ticker}>{a.ticker}</option>)}</select></label>
          <label className="text-sm text-ink-soft">Date (validation period only{vp ? `: ${vp.start} to ${vp.end}` : ""})<input id="bt-date" className="input mt-1" type="date" min={vp?.start} max={vp?.end} value={date} onChange={(e) => setDate(e.target.value)} /></label>
          <Button disabled={!date || bt.isPending} onClick={() => bt.mutate(ticker)}>{bt.isPending ? "Model warming up..." : "Compare"}</Button>
        </div>
        {assets.data && <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Quick run for a stock">
          <span className="self-center text-xs text-ink-soft">{date ? "Run another:" : "Pick a date, then click a stock to run it:"}</span>
          {assets.data.map((a: any) => <button key={a.ticker} disabled={!date || bt.isPending} onClick={() => runFor(a.ticker)} aria-pressed={a.ticker === ticker}
            className={`rounded-full border px-2.5 py-0.5 text-xs transition disabled:opacity-40 ${a.ticker === ticker ? "border-brand text-brand" : "border-line text-ink-soft hover:border-brand hover:text-ink"}`}>{a.ticker}</button>)}
        </div>}
        {bt.error && <div className="mt-3"><ErrorBox error={bt.error} /></div>}
        {bt.data && <div className="mt-4">
          <p className="mb-2 text-sm text-ink-soft">{bt.data.series} forecast made on <b className="text-ink">{bt.data.as_of}</b></p>
          <div className="grid gap-3 md:grid-cols-2">{Object.entries(bt.data.forecasts).map(([h, f]: any) => {
            const known = f.realized != null, hit = known && f.realized >= f.p10 && f.realized <= f.p90, e = known ? (f.realized / f.p50 - 1) * 100 : null;
            return (
              <div key={h} className="card">
                <div className="mb-2 flex items-center justify-between"><h3 className="font-semibold">{h} trading days ahead</h3>{known ? <Badge tone={hit ? "up" : "down"}>{hit ? "Inside range" : "Outside range"}</Badge> : <Badge>not yet known</Badge>}</div>
                <RangeBar lo={f.p10} mid={f.p50} hi={f.p90} mark={known ? f.realized : f.last} markLabel={known ? "Actual" : "Price then"} />
                <dl className="num mt-2 grid grid-cols-3 gap-x-2 gap-y-1 text-xs"><div><dt className="label">Price then</dt><dd>{num(f.last)}</dd></div><div><dt className="label">Low</dt><dd>{num(f.p10)}</dd></div><div><dt className="label">Likely</dt><dd>{num(f.p50)}</dd></div>
                  <div><dt className="label">High</dt><dd>{num(f.p90)}</dd></div><div><dt className="label">Actual</dt><dd>{known ? num(f.realized) : "-"}</dd></div><div><dt className="label">Likely was off by</dt><dd className={e == null ? "" : Math.abs(e) < 5 ? "text-up" : "text-warn"}>{e == null ? "-" : `${e >= 0 ? "+" : ""}${e.toFixed(1)}%`}</dd></div></dl>
              </div>);
          })}</div></div>}
        {history.length > 0 && <div className="mt-4">
          <h3 className="mb-1 text-sm font-semibold">This session's runs</h3>
          <Table left maxH="14rem"><thead><tr><th>Time</th><th>Stock</th><th>Date</th><th>5d</th><th>5d error</th><th>21d</th><th>21d error</th></tr></thead>
            <tbody>{history.map((r, i) => <tr key={i}><td>{r.at}</td><td>{r.ticker}</td><td>{r.date}</td><td>{yn(r.hits["5"])}</td><td>{r.err["5"] == null ? "-" : r.err["5"]!.toFixed(1) + "%"}</td><td>{yn(r.hits["21"])}</td><td>{r.err["21"] == null ? "-" : r.err["21"]!.toFixed(1) + "%"}</td></tr>)}</tbody></Table>
          <p className="mt-1 text-xs text-ink-soft">Kept in this page only; it clears on refresh.</p>
        </div>}
      </Panel></ScrollSlide>

      <ScrollSlide from="right"><Panel title="VaR backtest (Kupiec test)">
        <How title="How it works">
          <p>For each of the last 250 trading days, the model computes a 1-day 95% Value at Risk from the window of historical returns before that day: the loss that should be exceeded only 5% of the time. It then compares it with that day's real portfolio return.</p>
          <p>A day where the real loss was worse than VaR is a breach. At 95% you expect about 5% of days, so about 12.5 breaches in 250 days.</p>
          <p>The Kupiec proportion-of-failures test turns the breach count into a likelihood-ratio (LR) statistic. If LR is below the 3.84 critical value (chi-square, 1 degree of freedom, 95%), the breach count is consistent with 5%: PASS. At or above 3.84 means too many or too few breaches: FAIL, and the VaR is either understating or overstating risk.</p>
        </How>
        <label className="text-sm text-ink-soft">Portfolio<select id="bt-portfolio" className="input mt-1 !w-auto" value={pid} onChange={(e) => setPid(e.target.value)}><option value="">Choose a portfolio...</option>{pfs.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        {pid && <div className="mt-3"><Async q={vb} rows={4}>{(d: any) => {
          const months = Object.entries(d.breach_dates.reduce((a: any, x: string) => ({ ...a, [x.slice(0, 7)]: (a[x.slice(0, 7)] ?? 0) + 1 }), {})).map(([m, c]) => ({ month: m, breaches: c as number }));
          return (<div className="space-y-4">
            <div className="flex items-center gap-2"><span className="text-sm text-ink-soft">Result:</span><Badge tone={d.accepted ? "up" : "down"}>{d.accepted ? "PASS: model accepted at 95%" : "FAIL: model rejected at 95%"}</Badge></div>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
              <StatTile label="Breaches" value={d.breaches} format={(n) => String(Math.round(n))} sub={`in ${d.days} days`} tone={d.accepted ? "neutral" : "down"} />
              <StatTile delay={0.05} label="Expected" value={d.expected} format={(n) => num(n, 1)} sub="5% of days" />
              <StatTile delay={0.1} label="Breach rate" value={d.breaches / d.days} format={(n) => (n * 100).toFixed(1) + "%"} sub="target 5.0%" />
              <StatTile delay={0.15} label="Kupiec LR" value={d.kupiec_lr} format={(n) => num(n, 2)} sub="critical value 3.84" tone={d.accepted ? "up" : "down"} />
              <StatTile delay={0.2} label="p-value" value={d.p_value} format={(n) => num(n, 3)} sub="above 0.05 = pass" tone={d.accepted ? "up" : "down"} />
            </div>
            <div><h3 className="mb-1 text-sm font-semibold">Breaches per month</h3>
              <GroupBars data={months} x="month" unit="" height={320} series={[{ key: "breaches", name: "Breaches", color: "#b4476b" }]} /></div>
            <div><h3 className="mb-1 text-sm font-semibold">Breach dates ({d.breach_dates.length})</h3>
              {d.breach_dates.length === 0 ? <p className="text-sm text-ink-soft">No breaches in the test window.</p> :
                <Table left maxH="16rem"><thead><tr><th>#</th><th>Date</th></tr></thead><tbody>{d.breach_dates.map((x: string, i: number) => <tr key={x}><td>{i + 1}</td><td>{x}</td></tr>)}</tbody></Table>}
              <p className="mt-1 text-xs text-ink-soft">The API returns breach dates only, not the daily P&L or VaR series, so a P&L-vs-VaR line cannot be drawn.</p></div>
          </div>);
        }}</Async></div>}
      </Panel></ScrollSlide>
      <Disclaimer />
    </div>
  );
}
