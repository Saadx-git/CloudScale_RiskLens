import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Async, Disclaimer, Panel, RegimeBadge } from "../components/ui";
import { currentUser, signIn } from "../lib/auth";
import { config } from "../lib/config";

export default function Landing() {
  const [signedIn, setSignedIn] = useState(false);
  useEffect(() => { currentUser().then((u) => setSignedIn(!!u)); }, []);
  const market = useQuery({
    queryKey: ["market"],
    queryFn: async () => {
      const r = await fetch(config().marketApiUrl);
      if (!r.ok) throw new Error("Market data is not available right now");
      return r.json();
    },
  });
  return (
    <div className="grid gap-6 py-6 md:grid-cols-2">
      <div className="space-y-4">
        <h1 className="text-3xl font-bold leading-tight">See the risk in your PSX portfolio before the market shows it to you.</h1>
        <p className="text-ink-soft dark:text-slate-300">
          Enter your holdings and RiskLens measures volatility, drawdown, value-at-risk and concentration, stress-tests the rupee,
          the index and interest rates, and forecasts each stock's likely price range from daily PSX closes.
        </p>
        {signedIn ? <Link to="/portfolios" className="btn">Open my portfolios</Link> : <button className="btn" onClick={signIn}>Sign in or create an account</button>}
        <Disclaimer />
      </div>
      <Panel title="Market today" right={<RegimeBadge regime={market.data?.regime} />}>
        <Async q={market}>
          {(m) => !m.as_of ? <p className="text-sm">No price data loaded yet.</p> : (
            <div className="space-y-3 text-sm">
              <div>KSE-100 <b className="tabular-nums">{m.kse100 ? Math.round(m.kse100.close).toLocaleString() : "-"}</b>
                {m.kse100 && <span className={m.kse100.change_pct >= 0 ? "ml-2 text-emerald-600" : "ml-2 text-red-600"}>{m.kse100.change_pct}%</span>}
                <span className="ml-2 text-xs text-ink-soft">as of {m.as_of}</span></div>
              <div className="grid grid-cols-2 gap-4">
                {(["up", "down"] as const).map((k) => (
                  <div key={k}><div className="label">{k === "up" ? "Top gainers" : "Top decliners"}</div>
                    {m.top_movers[k].map((x: any) => <div key={x.ticker} className="flex justify-between"><span>{x.ticker}</span><span className={x.change_pct >= 0 ? "text-emerald-600" : "text-red-600"}>{x.change_pct}%</span></div>)}
                  </div>
                ))}
              </div>
            </div>
          )}
        </Async>
      </Panel>
    </div>
  );
}
