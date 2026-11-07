import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { DashboardMock, ICONS, Icon, Logo, Scene } from "../components/landing/art";
import { Async, Disclaimer, Panel, RegimeBadge } from "../components/ui";
import { currentUser, signIn, signUp } from "../lib/auth";
import { config } from "../lib/config";

const SOFT = "text-ink-soft dark:text-slate-300";
const BTN = "btn !px-5 !py-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-brand";
const GHOST = "btn-ghost !px-5 !py-3 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand";
const SECTION = "scroll-mt-20 rounded-3xl px-5 py-12 md:px-10 md:py-16";
const ALT = "bg-white/70 dark:bg-slate-900/40";

const NAV = [["features", "Features"], ["story", "Story"], ["how", "How it works"], ["faq", "FAQ"]] as const;

const STORY = [
  { n: 1 as const, tag: "The worry", title: "Ayesha thinks she is diversified", text: "Ayesha is a 32-year-old engineer in Lahore. Her savings sit in OGDC, PPL, HBL and LUCK, four well-known names, so she feels safe. Then an oil price shock, a rupee slide and a KSE-100 sell-off arrive in the same month. Two of her four stocks are oil and gas, and they fall together. She has no idea how much she could actually lose.", solved: "RiskLens exists for exactly this moment: knowing the number before the headline.", icon: "pie" },
  { n: 2 as const, tag: "Chapter 1", title: "She imports her holdings in 30 seconds", text: "A friend shares RiskLens. Ayesha signs up with her email, uploads her broker's holdings CSV (or types the positions into the portfolio builder) and her portfolio appears, valued at the latest PSX close.", solved: "Solved by: CSV holdings upload and the portfolio builder.", icon: "upload" },
  { n: 3 as const, tag: "Chapter 2", title: "She finally sees her real risk", text: "The dashboard answers in rupees: with 95% confidence, she should not lose more than Rs X tomorrow. Her concentration score (HHI) is higher than she expected, and the risk contribution chart shows one stock driving most of her risk, far more than its share of her money.", solved: "Solved by: historical VaR / CVaR, HHI concentration and risk contribution.", icon: "gauge" },
  { n: 4 as const, tag: "Chapter 3", title: "She stress-tests the bad days, then asks the AI", text: "She runs the presets: an equity crash, a rupee crash, a rate hike. Each returns the rupee loss on her portfolio. Then she types: \"What if oil drops 20% and the rupee slides 10%?\" The AI turns her sentence into shocks, runs the stress test and explains the result in plain English.", solved: "Solved by: stress test presets, custom sliders and AI what-if.", icon: "chat" },
  { n: 5 as const, tag: "Chapter 4", title: "She sets limits and lets RiskLens watch", text: "Ayesha trims her biggest position and sets alert limits: VaR, drawdown, concentration and maximum single-stock weight. The night the market breaches one, an email lands in her inbox. She acts calmly instead of finding out from the news.", solved: "Solved by: risk limit alerts (nightly check, email via Amazon SNS).", icon: "bell" },
];

const PAINS = [
  ["\"I don't know how much I could lose.\"", "Historical, parametric and Monte Carlo VaR in rupees, plus CVaR.", "gauge"],
  ["\"My stocks all fall together.\"", "Correlation heatmap and risk contribution show what really moves as one.", "grid"],
  ["\"What happens if the rupee crashes?\"", "Stress presets and custom shocks: rupee, KSE-100, rates, gold.", "bolt"],
  ["\"I can't model scenarios myself.\"", "Ask in plain English; the AI converts it to shocks and runs it.", "chat"],
  ["\"I only notice problems after they hit.\"", "Set limits and get an email when the nightly check breaches one.", "bell"],
  ["\"Are these risk numbers even reliable?\"", "A VaR backtest with the Kupiec test checks the numbers against reality.", "check"],
] as const;

const FEATURES: { id: string; icon: string; title: string; body: string; bullets: string[] }[] = [
  { id: "risk", icon: "gauge", title: "Risk dashboard", body: "One page with the value of your portfolio and the numbers that matter.", bullets: ["VaR and CVaR: historical, parametric and Monte Carlo (queued job)", "Volatility, Sharpe, beta vs KSE-100, max drawdown", "HHI concentration, risk contribution, correlation heatmap", "Allocation by stock, sector and asset class"] },
  { id: "stress", icon: "bolt", title: "Stress testing", body: "Replay the shocks Pakistani investors actually worry about.", bullets: ["5 PSX presets: PKR crash, equity crash, rate hike, gold rally, combined 2022-style shock", "Custom shocks with sliders", "Rupee loss per scenario on your holdings"] },
  { id: "ai", icon: "chat", title: "AI what-if and narrative", body: "Plain-English questions in, a runnable stress test and an explanation out.", bullets: ["Amazon Bedrock (Amazon Nova) converts your sentence into shocks", "Numbers come from the risk engine, not from the model", "Guardrails against prompt injection; invalid output is rejected", "AI risk narrative explains where your risk comes from"] },
  { id: "forecast", icon: "trend", title: "ML price forecasts", body: "Ranges, not promises.", bullets: ["XGBoost on Amazon SageMaker, 5 and 21 trading days ahead", "P10 / P50 / P90 bands per holding and a portfolio fan chart", "Honest note: the point forecast is about as good as a no-change baseline. The bands are the useful part."] },
  { id: "backtest", icon: "check", title: "VaR backtest", body: "Check the risk numbers against what really happened.", bullets: ["Rolling 1-day VaR over the past 250 days vs realized P&L", "Breach count and Kupiec test verdict", "Forecast time-travel for a past date"] },
  { id: "alerts", icon: "bell", title: "Alerts", body: "Let the nightly job do the watching.", bullets: ["Limits on VaR %, drawdown, HHI and max single weight", "Email via Amazon SNS when a limit is breached", "Alert history per portfolio"] },
  { id: "reports", icon: "doc", title: "PDF reports", body: "A shareable 7-page risk report.", bullets: ["Metrics, charts and the AI narrative in one PDF", "Delivered through expiring signed download links", "Email when your report is ready"] },
  { id: "market", icon: "globe", title: "Market regime", body: "A public read on the market, no account needed.", bullets: ["Calm / Volatile / Stressed label from recent KSE-100 volatility", "Index level and top movers (see the live card above)"] },
];

const STEPS = [["Import", "Upload a CSV or add holdings by form.", "upload"], ["Analyze", "See VaR, concentration, stress losses and forecasts.", "gauge"], ["Act", "Rebalance, set limits, get alerted, export a report.", "bell"]] as const;

const STATS = [["46,000+", "daily prices since 2017"], ["19", "price series"], ["15", "PSX blue-chip stocks"], ["5", "stress presets"], ["3", "VaR methods"], ["Nightly", "risk recompute"]];

const STACK = ["CloudFront", "ALB + Auto Scaling", "RDS PostgreSQL", "Lambda", "SQS", "SageMaker", "Bedrock"];

const FAQ = [
  ["Is my data private?", "Your portfolios are tied to your account (sign-in through Amazon Cognito) and only you can open them. We only need an email address and your holdings; no broker login or trading access."],
  ["Which stocks are covered?", "15 PSX blue-chips across the major sectors, plus the KSE-100 index, gold (PKR), USD/PKR and a T-bill/cash proxy."],
  ["Is this investment advice?", "No. RiskLens is an analytical tool. It does not recommend buying or selling anything and does not promise returns."],
  ["How often is data updated?", "End-of-day prices are loaded each trading day after the PSX close, and the nightly job recomputes risk and checks your alerts. It is end-of-day data, not real-time."],
  ["Does it cost anything?", "Creating an account and using RiskLens is free."],
  ["How accurate are the forecasts?", "Modest. The point forecast is about as good as a naive \"price stays the same\" guess, and the app shows that comparison. Use the P10-P90 range to judge uncertainty, and the VaR backtest to see how the risk numbers held up."],
] as const;

function Head({ eyebrow, title, sub }: { eyebrow: string; title: string; sub?: string }) {
  return (
    <div className="mx-auto mb-10 max-w-2xl text-center">
      <p className="text-xs font-semibold uppercase tracking-widest text-brand dark:text-brand-dark">{eyebrow}</p>
      <h2 className="mt-2 text-2xl font-bold leading-tight md:text-4xl">{title}</h2>
      {sub && <p className={`mt-3 ${SOFT}`}>{sub}</p>}
    </div>
  );
}

function IconBadge({ name }: { name: string }) {
  return <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-brand/10 text-brand dark:bg-brand-dark/15 dark:text-brand-dark"><Icon d={ICONS[name]} /></span>;
}

const CARD = "rounded-2xl border bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md focus-within:ring-2 focus-within:ring-brand dark:bg-slate-900/60";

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
  const go = (id: string) => (e: React.MouseEvent) => {
    e.preventDefault();
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  };
  const cta = (): ReactNode => signedIn
    ? <Link to="/portfolios" className={BTN}>Open my portfolios</Link>
    : (
      <>
        <button className={BTN} onClick={signUp}>Create free account</button>
        <button className={GHOST} onClick={signIn}>Sign in</button>
      </>
    );

  return (
    <div className="space-y-6 pb-6">
      {/* sticky anchor nav */}
      <nav aria-label="Page sections" className="sticky top-0 z-20 -mx-4 border-b bg-[var(--bg)]/90 px-4 py-2 backdrop-blur" style={{ borderColor: "var(--line)" }}>
        <div className="flex items-center gap-4 text-sm">
          <a href="#top" onClick={go("top")} className="flex items-center gap-2 font-bold text-brand dark:text-brand-dark"><Logo className="h-6 w-6" />RiskLens</a>
          <div className="ml-2 hidden gap-4 sm:flex">
            {NAV.map(([id, l]) => <a key={id} href={`#${id}`} onClick={go(id)} className={`rounded px-1 hover:text-brand focus:outline-none focus-visible:ring-2 focus-visible:ring-brand dark:hover:text-brand-dark ${SOFT}`}>{l}</a>)}
          </div>
          <div className="ml-auto flex items-center gap-2">
            {signedIn ? <Link to="/portfolios" className="btn">My portfolios</Link> : (
              <>
                <button className="btn-ghost" onClick={signIn}>Sign in</button>
                <button className="btn" onClick={signUp}>Create account</button>
              </>
            )}
          </div>
        </div>
        <div className="mt-1 flex gap-4 overflow-x-auto text-xs sm:hidden">
          {NAV.map(([id, l]) => <a key={id} href={`#${id}`} onClick={go(id)} className={`whitespace-nowrap py-1 ${SOFT}`}>{l}</a>)}
        </div>
      </nav>

      {/* 1. hero */}
      <section id="top" className="scroll-mt-20 overflow-hidden rounded-3xl bg-gradient-to-br from-[#0f2a43] via-[#0f3a52] to-[#0b6b5c] px-5 py-12 text-white md:px-10 md:py-16">
        <div className="grid items-center gap-10 lg:grid-cols-2">
          <div className="space-y-5">
            <span className="inline-block rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-[#8fe3d1]">Free risk analytics for Pakistan Stock Exchange investors</span>
            <h1 className="text-4xl font-bold leading-[1.1] md:text-5xl">See the risk in your PSX portfolio <span className="text-[#2fc0a6]">before the market shows it to you.</span></h1>
            <p className="max-w-xl text-lg text-slate-200">Add your holdings and find out in rupees how much you could lose tomorrow, what a crash or a rupee slide would do, and which stock is quietly driving your risk.</p>
            <div className="flex flex-wrap gap-3 [&_.btn]:!bg-[#2fc0a6] [&_.btn]:!text-[#0f2a43] [&_.btn-ghost]:border-white/40 [&_.btn-ghost]:text-white [&_.btn-ghost:hover]:bg-white/10">{cta()}</div>
            {!signedIn && <p className="text-xs text-slate-300">Sign-up needs only an email address; we send a verification code.</p>}
          </div>
          <div className="rounded-2xl bg-white/5 p-2 shadow-2xl ring-1 ring-white/15"><DashboardMock /></div>
        </div>
        <div className="mt-10 border-t border-white/15 pt-6 text-sm text-slate-300">
          <p className="mb-2 text-xs uppercase tracking-widest text-slate-400">Built on AWS</p>
          <ul className="flex flex-wrap gap-2">{STACK.map((s) => <li key={s} className="rounded-full bg-white/10 px-3 py-1 text-xs">{s}</li>)}</ul>
          <p className="mt-3">10 years of PSX data: 15 blue-chip stocks, the KSE-100, gold and USD/PKR.</p>
        </div>
      </section>

      {/* live market */}
      <section aria-label="Market today" className="grid gap-4 md:grid-cols-[1fr_2fr] md:items-center">
        <div>
          <h2 className="text-xl font-bold">The market, right now</h2>
          <p className={`mt-1 text-sm ${SOFT}`}>This card is public and live: the same data RiskLens uses for its regime label. Sign in to see how it touches your own holdings.</p>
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
      </section>

      {/* 2. story */}
      <section id="story" className={`${SECTION} ${ALT}`} aria-labelledby="story-h">
        <Head eyebrow="A story you may recognise" title="Meet Ayesha" sub="Ayesha is a fictional investor. Her situation is a common one." />
        <h2 id="story-h" className="sr-only">Meet Ayesha</h2>
        <ol className="mx-auto max-w-5xl space-y-10">
          {STORY.map((c, i) => (
            <li key={c.n} className={`grid items-center gap-6 md:grid-cols-2 ${i % 2 ? "md:[&>div:first-child]:order-2" : ""}`}>
              <div className="space-y-3">
                <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-brand dark:text-brand-dark"><IconBadge name={c.icon} />{c.tag}</p>
                <h3 className="text-xl font-bold md:text-2xl">{c.title}</h3>
                <p className={SOFT}>{c.text}</p>
                <p className="rounded-lg border-l-4 border-brand bg-brand/5 px-3 py-2 text-sm font-medium dark:border-brand-dark dark:bg-brand-dark/10">{c.solved}</p>
              </div>
              <div className="overflow-hidden rounded-2xl shadow-md ring-1 ring-black/5"><Scene n={c.n} /></div>
            </li>
          ))}
        </ol>
        <p className={`mx-auto mt-10 max-w-2xl text-center text-sm ${SOFT}`}>Ayesha sleeps better because she knows her numbers, not because RiskLens promised her anything. It never predicts returns and it is an analytical tool, not investment advice.</p>
      </section>

      {/* 3. pains */}
      <section className={SECTION} aria-labelledby="pains-h">
        <Head eyebrow="Problem to solution" title="Six worries every PSX investor has" sub="And the RiskLens feature built for each." />
        <h2 id="pains-h" className="sr-only">Problems and solutions</h2>
        <ul className="mx-auto grid max-w-5xl gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {PAINS.map(([p, s, ic]) => (
            <li key={p} className={CARD} style={{ borderColor: "var(--line)" }}>
              <IconBadge name={ic} />
              <p className="mt-3 font-semibold">{p}</p>
              <p className={`mt-1 text-sm ${SOFT}`}>{s}</p>
            </li>
          ))}
        </ul>
      </section>

      {/* 4. features */}
      <section id="features" className={`${SECTION} ${ALT}`} aria-labelledby="feat-h">
        <Head eyebrow="Features" title="Everything you need to understand your risk" sub="Built for end-of-day PSX data and the way Pakistani retail investors hold stocks." />
        <h2 id="feat-h" className="sr-only">Features</h2>
        <ul className="mx-auto grid max-w-6xl gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map((f) => (
            <li key={f.id} className={CARD} style={{ borderColor: "var(--line)" }}>
              <IconBadge name={f.icon} />
              <h3 className="mt-3 font-semibold">{f.title}</h3>
              <p className={`mt-1 text-sm ${SOFT}`}>{f.body}</p>
              <ul className="mt-3 space-y-1.5 text-sm">
                {f.bullets.map((b) => <li key={b} className="flex gap-2"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand dark:bg-brand-dark" /><span>{b}</span></li>)}
              </ul>
            </li>
          ))}
        </ul>
      </section>

      {/* 5. how it works + architecture */}
      <section id="how" className={SECTION} aria-labelledby="how-h">
        <Head eyebrow="How it works" title="From CSV to clarity in three steps" />
        <h2 id="how-h" className="sr-only">How it works</h2>
        <ol className="mx-auto grid max-w-4xl gap-4 md:grid-cols-3">
          {STEPS.map(([t, d, ic], i) => (
            <li key={t} className={`${CARD} text-center`} style={{ borderColor: "var(--line)" }}>
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-[#0f2a43] text-[#2fc0a6]"><Icon d={ICONS[ic]} /></div>
              <p className="mt-3 text-xs font-semibold text-brand dark:text-brand-dark">Step {i + 1}</p>
              <h3 className="text-lg font-bold">{t}</h3>
              <p className={`mt-1 text-sm ${SOFT}`}>{d}</p>
            </li>
          ))}
        </ol>
        <div className="mx-auto mt-10 max-w-4xl rounded-2xl bg-[#0f2a43] p-5 text-slate-200">
          <h3 className="font-semibold text-white">Under the hood</h3>
          <p className="mt-1 text-sm">A React app served from CloudFront talks to a FastAPI backend on an Application Load Balancer with Auto Scaling, backed by RDS PostgreSQL. A scheduled Lambda loads end-of-day prices, SQS queues the heavy jobs (nightly recompute, Monte Carlo), SageMaker serves the XGBoost forecasts, and Bedrock powers the what-if and narrative. The risk engine is plain numpy and pandas, covered by unit tests.</p>
          <ul className="mt-3 flex flex-wrap gap-2">{STACK.map((s) => <li key={s} className="rounded-full bg-white/10 px-3 py-1 text-xs">{s}</li>)}</ul>
        </div>
      </section>

      {/* 6. numbers */}
      <section aria-label="RiskLens in numbers" className="rounded-3xl bg-gradient-to-r from-[#0f2a43] to-[#0b6b5c] px-5 py-10 text-white md:px-10">
        <ul className="mx-auto grid max-w-5xl grid-cols-2 gap-6 text-center md:grid-cols-3 lg:grid-cols-6">
          {STATS.map(([n, l]) => <li key={l}><div className="text-3xl font-bold text-[#2fc0a6]">{n}</div><div className="mt-1 text-xs text-slate-200">{l}</div></li>)}
        </ul>
      </section>

      {/* 7. FAQ */}
      <section id="faq" className={`${SECTION} ${ALT}`} aria-labelledby="faq-h">
        <Head eyebrow="FAQ" title="Questions you may have" />
        <h2 id="faq-h" className="sr-only">Frequently asked questions</h2>
        <div className="mx-auto max-w-3xl space-y-3">
          {FAQ.map(([q, a]) => (
            <details key={q} className="group rounded-xl border bg-white px-4 py-3 dark:bg-slate-900/60" style={{ borderColor: "var(--line)" }}>
              <summary className="flex cursor-pointer list-none items-center justify-between gap-3 rounded font-medium focus:outline-none focus-visible:ring-2 focus-visible:ring-brand">
                {q}<span aria-hidden="true" className="text-brand transition group-open:rotate-45 dark:text-brand-dark">+</span>
              </summary>
              <p className={`mt-2 text-sm ${SOFT}`}>{a}</p>
            </details>
          ))}
        </div>
      </section>

      {/* final CTA */}
      <section className="rounded-3xl bg-gradient-to-br from-[#0f2a43] to-[#0b6b5c] px-5 py-14 text-center text-white md:px-10">
        <h2 className="text-2xl font-bold md:text-4xl">Know your risk before the market tells you.</h2>
        <p className="mx-auto mt-3 max-w-xl text-slate-200">Import your holdings, see your numbers and stress-test the bad days. It is free and takes a few minutes.</p>
        <div className="mt-6 flex flex-wrap justify-center gap-3 [&_.btn]:!bg-[#2fc0a6] [&_.btn]:!text-[#0f2a43] [&_.btn-ghost]:border-white/40 [&_.btn-ghost]:text-white [&_.btn-ghost:hover]:bg-white/10">{cta()}</div>
      </section>

      <div className={`space-y-1 text-center text-xs ${SOFT}`}>
        <Disclaimer />
        <p>RiskLens uses end-of-day data and historical statistics. Past behaviour does not guarantee future results. Ayesha and the sample figures on this page are illustrative.</p>
      </div>
    </div>
  );
}
