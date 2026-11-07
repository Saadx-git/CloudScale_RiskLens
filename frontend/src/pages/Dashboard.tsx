import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Donut, DrawdownChart, Heatmap, Line1, WeightVsRisk } from "../components/charts";
import { Async, Button, Disclaimer, EmptyState, ErrorBox, PageHeader, Panel, RegimeBadge, StatTile, Table, Tabs } from "../components/ui";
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
    <>
      <Link className="btn-ghost" to={`/portfolios/${id}/holdings`}>Holdings</Link>
      <Link className="btn-ghost" to={`/portfolios/${id}/stress`}>Stress tests</Link>
      <Link className="btn-ghost" to={`/portfolios/${id}/forecast`}>Forecast</Link>
      <Link className="btn-ghost" to={`/portfolios/${id}/report`}>Report</Link>
      <Link className="btn-ghost" to={`/portfolios/${id}/alerts`}>Alerts</Link>
    </>
  );
  return (
    <div className="space-y-4">
      <PageHeader title={pf.data?.name ?? "Portfolio"}
        sub={risk.data && <span className="flex flex-wrap items-center gap-x-3 gap-y-1">Value <b className="num text-ink">{pkr(risk.data.allocation.market_value)}</b> as of {risk.data.as_of} <RegimeBadge regime={risk.data.regime?.regime} /></span>}
        right={<><Button onClick={recompute}>Recompute</Button>{nav}</>} />
      <Async q={risk} rows={4}>
        {(r) => (<>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <StatTile delay={0} label="Volatility (annual)" value={r.ann_vol} format={(n) => pct(n)} />
            <StatTile delay={0.05} label="Sharpe" value={r.sharpe} format={(n) => num(n)} tone={r.sharpe >= 0 ? "up" : "down"} />
            <StatTile delay={0.1} label="Beta vs KSE-100" value={r.beta_kse100} format={(n) => num(n)} />
            <StatTile delay={0.15} label="Max drawdown" value={r.max_drawdown} format={(n) => pct(n)} sub="past year" tone="down" />
            <StatTile delay={0.05} label="1-day VaR 95%" value={r.var.var95_1d} format={pkr} sub={pct(r.var.var95_pct, 2) + " of value"} tone="warn" />
            <StatTile delay={0.1} label="1-day VaR 99%" value={r.var.var99_1d} format={pkr} tone="warn" />
            <StatTile delay={0.15} label="Expected shortfall 95%" value={r.var.es95_1d} format={pkr} tone="down" />
            <StatTile delay={0.2} label="Concentration (HHI)" value={r.concentration.hhi} format={(n) => num(n, 3)} sub={`${num(r.concentration.effective_n, 1)} effective holdings`} />
          </div>
          <div className="space-y-4">
            <div><Panel title="Allocation" right={<Tabs label="Group allocation by" value={view} onChange={setView} tabs={[{ id: "sector", label: "Sector" }, { id: "ticker", label: "Stock" }, { id: "asset_class", label: "Asset class" }]} />}>
              <Donut data={r.allocation[view]} height={360} />
            </Panel></div>
            <div><Panel title="Share of money vs share of risk"><WeightVsRisk rc={r.risk_contribution} height={360} /></Panel></div>
            <div><Panel title="Correlation"><Heatmap tickers={r.correlation.tickers} matrix={r.correlation.matrix} /></Panel></div>
            <div><Panel title="Daily VaR95 history">
              <Async q={hist}>{(h: any[]) => h.length < 2 ? <EmptyState title="History is still building">Not enough price history yet for these holdings.</EmptyState> : (
                <>
                  <Line1 data={h.map((x) => ({ date: x.as_of, v: Number(x.var95_1d) }))} x="date" y="v" label="VaR95" height={340} />
                  {h.some((x) => x.modeled) && <p className="mt-2 text-xs text-ink-soft">Days before your first nightly snapshot are modeled from price history with today's holdings ({h.filter((x) => x.modeled).length} days); later days are the saved nightly snapshots ({h.filter((x) => !x.modeled).length}).</p>}
                </>)}</Async>
            </Panel></div>
            <div><Panel title="Drawdown (past year)"><DrawdownChart data={r.drawdown_series ?? []} height={340} /></Panel></div>
            <div><Panel title="21-day forecast" right={<Link className="text-sm text-brand hover:underline" to={`/portfolios/${id}/forecast`}>Open forecast</Link>}>
              {fc.isLoading ? <p className="text-sm text-ink-soft">Loading...</p> : fc.error ? <EmptyState title="Forecasts are not available yet" /> : (
                <Table><thead><tr><th>Stock</th><th>Low</th><th>Likely</th><th>High</th><th>Likely vs last</th></tr></thead>
                  <tbody>{fc.data.holdings.map((h: any) => <tr key={h.ticker}><td>{h.ticker}</td><td>{num(h.p10)}</td><td>{num(h.p50)}</td><td>{num(h.p90)}</td><td className={h.p50 >= h.last ? "text-up" : "text-down"}>{num((h.p50 / h.last - 1) * 100, 1)}%</td></tr>)}</tbody></Table>)}
            </Panel></div>
          </div>
          <div><Panel title="AI risk narrative" right={<Button onClick={() => narrative.mutate()} disabled={narrative.isPending}>{narrative.isPending ? "Model warming up..." : "Explain my risk"}</Button>}>
            {narrative.data ? <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-ink">{narrative.data.narrative}</pre> : narrative.error ? <ErrorBox error={narrative.error} /> : <p className="text-sm text-ink-soft">Plain-language explanation built only from the numbers above.</p>}
            <div className="mt-2"><Disclaimer /></div>
          </Panel></div>
        </>)}
      </Async>
    </div>
  );
}
