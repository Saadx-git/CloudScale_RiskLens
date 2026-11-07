import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Line1 } from "../components/charts";
import { Async, Disclaimer, ErrorBox, Panel } from "../components/ui";
import { api } from "../lib/api";
import { num } from "../lib/format";

export default function Backtest() {
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => api("/assets") });
  const pfs = useQuery({ queryKey: ["portfolios"], queryFn: () => api("/portfolios") });
  const [ticker, setTicker] = useState("HBL");
  const [date, setDate] = useState("");
  const ev = useQuery({ queryKey: ["eval"], queryFn: () => api("/forecasts/evaluation"), retry: false });
  const vp = ev.data?.validation;
  const [pid, setPid] = useState("");
  const bt = useMutation({ mutationFn: () => api(`/forecasts/backtest?series=${ticker}&date=${date}`) });
  const vb = useQuery({ queryKey: ["varbt", pid], enabled: !!pid, queryFn: () => api(`/portfolios/${pid}/var-backtest`) });
  return (
    <div className="space-y-4 py-4">
      <h1 className="text-xl font-semibold">Backtest</h1>
      <Panel title="Time travel: forecast at a past date vs what happened">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm">Stock<select id="bt-ticker" className="input" value={ticker} onChange={(e) => setTicker(e.target.value)}>{assets.data?.map((a: any) => <option key={a.ticker}>{a.ticker}</option>)}</select></label>
          <label className="text-sm">Date (validation period only{vp ? `: ${vp.start} to ${vp.end}` : ""})<input id="bt-date" className="input" type="date" min={vp?.start} max={vp?.end} value={date} onChange={(e) => setDate(e.target.value)} /></label>
          <button className="btn" disabled={!date || bt.isPending} onClick={() => bt.mutate()}>{bt.isPending ? "Model warming up..." : "Compare"}</button>
        </div>
        {bt.error && <div className="mt-3"><ErrorBox error={bt.error} /></div>}
        {bt.data && <table className="t mt-3"><thead><tr><th>Horizon</th><th>Price then</th><th>Low</th><th>Likely</th><th>High</th><th>Actual</th><th>Inside range?</th></tr></thead>
          <tbody>{Object.entries(bt.data.forecasts).map(([h, f]: any) => <tr key={h}><td>{h} days</td><td>{num(f.last)}</td><td>{num(f.p10)}</td><td>{num(f.p50)}</td><td>{num(f.p90)}</td><td>{f.realized == null ? "not yet known" : num(f.realized)}</td><td>{f.realized == null ? "-" : f.realized >= f.p10 && f.realized <= f.p90 ? "Yes" : "No"}</td></tr>)}</tbody></table>}
      </Panel>
      <Panel title="VaR backtest (Kupiec test)">
        <select id="bt-portfolio" className="input !w-auto" value={pid} onChange={(e) => setPid(e.target.value)}><option value="">Choose a portfolio...</option>{pfs.data?.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}</select>
        {pid && <div className="mt-3"><Async q={vb}>{(d: any) => (
          <>
            <p className="text-sm">{d.breaches} breaches in {d.days} days (expected about {d.expected}). Kupiec LR {num(d.kupiec_lr)}, p = {num(d.p_value, 3)}. <b>{d.accepted ? "Model accepted at 95%" : "Model rejected at 95%"}</b></p>
            <Line1 data={Object.entries(d.breach_dates.reduce((a: any, x: string) => ({ ...a, [x.slice(0, 7)]: (a[x.slice(0, 7)] ?? 0) + 1 }), {})).map(([m, c]) => ({ month: m, breaches: c as number }))} x="month" y="breaches" label="Breaches per month" color="#b4476b" />
          </>)}</Async></div>}
      </Panel>
      <Disclaimer />
    </div>
  );
}
