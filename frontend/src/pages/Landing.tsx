import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Async, Disclaimer, Panel, RegimeBadge } from "../components/ui";
import { currentUser, signIn, signUp } from "../lib/auth";
import { config } from "../lib/config";

const FEATURES = [
  ["Risk dashboard", "Volatility, drawdown, VaR and CVaR, plus concentration, for your actual PSX holdings."],
  ["Stress tests", "Replay PSX crash scenarios, rupee shocks and rate moves against your portfolio."],
  ["AI what-if", "Ask plain-language questions and get answers from Amazon Nova, grounded in your numbers."],
  ["Price forecasts", "ML forecasts from daily PSX closes, shown with honest uncertainty bands, not false precision."],
];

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
    <div className="space-y-10 py-6">
      <div className="grid items-start gap-6 md:grid-cols-2">
        <div className="space-y-4">
          <img src="/logo.svg" alt="" className="h-12 w-12" />
          <h1 className="text-3xl font-bold leading-tight md:text-4xl">RiskLens</h1>
          <p className="text-lg font-medium text-brand dark:text-brand-dark">See the risk in your PSX portfolio before the market shows it to you.</p>
          <p className="text-ink-soft dark:text-slate-300">Free analytics for Pakistan Stock Exchange investors. Add your holdings and stress-test them in minutes.</p>
          <div className="flex flex-wrap gap-3">
            {signedIn ? <Link to="/portfolios" className="btn !px-5 !py-3">Open my portfolios</Link> : (
              <>
                <button className="btn !px-5 !py-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-brand" onClick={signUp}>Create account</button>
                <button className="btn-ghost !px-5 !py-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand" onClick={signIn}>Sign in</button>
              </>
            )}
          </div>
          {!signedIn && <p className="text-xs text-ink-soft dark:text-slate-400">Sign-up needs only an email address; we send a verification code.</p>}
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
      <section aria-labelledby="features">
        <h2 id="features" className="sr-only">Features</h2>
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map(([t, d]) => (
            <li key={t} className="card"><h3 className="font-semibold">{t}</h3><p className="mt-1 text-sm text-ink-soft dark:text-slate-300">{d}</p></li>
          ))}
        </ul>
      </section>
    </div>
  );
}
