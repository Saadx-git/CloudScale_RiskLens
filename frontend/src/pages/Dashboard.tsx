import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Donut, DrawdownChart, Heatmap, Line1, WeightVsRisk } from "../components/charts";
import { Async, Disclaimer, Kpi, Panel, RegimeBadge } from "../components/ui";
import { api, post } from "../lib/api";
import { num, pct, pkr } from "../lib/format";

export default function Dashboard() {
  const { id } = useParams();
  const qc = useQueryClient();
  const [view, setView] = useState<"ticker" | "sector" | "asset_class">("sector");
  const risk = useQuery({ queryKey: ["risk", id], queryFn: () => api(`/portfolios/${id}/risk`) });
  const hist = useQuery({ queryKey: ["risk-history", id], queryFn: () => api(`/portfolios/${id}/risk/history`) });
  const fc = useQuery({ queryKey: ["forecast", id, 21], queryFn: () => api(`/portfolios/${id}/forecast?horizon=21`), retry: false });
  const pf = useQuery({ queryKey: ["pf", id], queryFn: () => api(`/portfolios/${id}`) });
  const narrative = useMutation({ mutationFn: () => post(`/portfolios/${id}/narrative`) });
  const recompute = () => { qc.invalidateQueries({ queryKey: ["risk", id] }); qc.invalidateQueries({ queryKey: ["risk-history", id] }); };
  const nav = (
    <div className="flex flex-wrap gap-2 text-sm">
      <Link className="btn-ghost" to={`/portfolios/${id}/holdings`}>Holdings</Link>
      <Link className="btn-ghost" to={`/portfolios/${id}/stress`}>Stress tests</Link>
      <Link className="btn-ghost" to={`/portfolios/${id}/forecast`}>Forecast</Link>
      <Link className="btn-ghost" to={`/portfolios/${id}/report`}>Report</Link>
      <Link className="btn-ghost" to={`/portfolios/${id}/alerts`}>Alerts</Link>
    </div>
  );
  return (
    <div className="space-y-4 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">{pf.data?.name ?? "Portfolio"}</h1>
          {risk.data && <div className="mt-1 flex items-center gap-3 text-sm">Value <b>{pkr(risk.data.allocation.market_value)}</b> as of {risk.data.as_of} <RegimeBadge regime={risk.data.regime?.regime} /></div>}
        </div>
        <div className="flex items-center gap-2"><button className="btn" onClick={recompute}>Recompute</button>{nav}</div>
      </div>
      <Async q={risk} rows={4}>
        {(r) => (<>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Kpi label="Volatility (annual)" value={pct(r.ann_vol)} />
            <Kpi label="Sharpe" value={num(r.sharpe)} />
            <Kpi label="Beta vs KSE-100" value={num(r.beta_kse100)} />
            <Kpi label="Max drawdown" value={pct(r.max_drawdown)} sub="past year" />
            <Kpi label="1-day VaR 95%" value={pkr(r.var.var95_1d)} sub={pct(r.var.var95_pct, 2) + " of value"} />
            <Kpi label="1-day VaR 99%" value={pkr(r.var.var99_1d)} />
            <Kpi label="Expected shortfall 95%" value={pkr(r.var.es95_1d)} />
            <Kpi label="Concentration (HHI)" value={num(r.concentration.hhi, 3)} sub={`${num(r.concentration.effective_n, 1)} effective holdings`} />
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <Panel title="Allocation" right={<select className="input !w-auto" aria-label="Group by" value={view} onChange={(e) => setView(e.target.value as any)}><option value="sector">By sector</option><option value="ticker">By stock</option><option value="asset_class">By asset class</option></select>}>
              <Donut data={r.allocation[view]} />
            </Panel>
            <Panel title="Share of money vs share of risk"><WeightVsRisk rc={r.risk_contribution} /></Panel>
            <Panel title="Correlation"><Heatmap tickers={r.correlation.tickers} matrix={r.correlation.matrix} /></Panel>
            <Panel title="Daily VaR95 history">
              <Async q={hist}>{(h: any[]) => h.length < 2 ? <p className="text-sm">History builds up as nightly snapshots are saved ({h.length} so far).</p> : <Line1 data={h.map((x) => ({ date: x.as_of, v: Number(x.var95_1d) }))} x="date" y="v" label="VaR95" />}</Async>
            </Panel>
            <Panel title="Drawdown (past year)"><DrawdownChart data={r.drawdown_series ?? []} /></Panel>
            <Panel title="21-day forecast" right={<Link className="text-sm underline" to={`/portfolios/${id}/forecast`}>Open forecast</Link>}>
              {fc.isLoading ? <p className="text-sm">Loading...</p> : fc.error ? <p className="text-sm">Forecasts are not available yet.</p> : (
                <table className="t"><thead><tr><th>Stock</th><th>Low</th><th>Likely</th><th>High</th></tr></thead>
                  <tbody>{fc.data.holdings.map((h: any) => <tr key={h.ticker}><td>{h.ticker}</td><td>{num(h.p10)}</td><td>{num(h.p50)}</td><td>{num(h.p90)}</td></tr>)}</tbody></table>)}
            </Panel>
          </div>
          <Panel title="AI risk narrative" right={<button className="btn" onClick={() => narrative.mutate()} disabled={narrative.isPending}>{narrative.isPending ? "Model warming up..." : "Explain my risk"}</button>}>
            {narrative.data ? <pre className="whitespace-pre-wrap font-sans text-sm">{narrative.data.narrative}</pre> : narrative.error ? <p className="text-sm text-red-600">{String(narrative.error)}</p> : <p className="text-sm">Plain-language explanation built only from the numbers above.</p>}
            <div className="mt-2"><Disclaimer /></div>
          </Panel>
        </>)}
      </Async>
    </div>
  );
}
