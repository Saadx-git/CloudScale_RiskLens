import { motion, useReducedMotion, useScroll, useTransform } from "framer-motion";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { DashboardMock, ICONS, Icon, Logo, Scene } from "../components/landing/art";
import { useMarket } from "../components/Ticker";
import { Async, CountUp, Disclaimer, Panel, RegimeBadge, Reveal, ScrollSlide } from "../components/ui";
import { currentUser, signIn, signUp } from "../lib/auth";

const SOFT = "text-ink-soft";
const BTN = "btn !px-5 !py-3";
const GHOST = "btn-ghost !px-5 !py-3";
const SECTION = "scroll-mt-20 py-14 md:py-20";
const GLASS = "rounded-2xl border border-line bg-surface/90";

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
    <Reveal className="mx-auto mb-10 max-w-2xl text-center">
      <p className="text-sm font-medium text-brand">{eyebrow}</p>
      <h2 className="mt-2 text-3xl font-bold leading-tight tracking-tight md:text-4xl">{title}</h2>
      {sub && <p className={`mt-3 ${SOFT}`}>{sub}</p>}
    </Reveal>
  );
}

function IconBadge({ name }: { name: string }) {
  return <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-brand/10 text-brand ring-1 ring-brand/20"><Icon d={ICONS[name]} /></span>;
}

const CARD = `${GLASS} p-5 transition-[border-color,box-shadow,transform] duration-300 hover:-translate-y-1 hover:border-[#2c4a63] hover:shadow-[0_0_32px_-8px_rgba(47,192,166,.4)] focus-within:border-brand`;

/** "46,000+" counts up its numeric part; "Nightly" renders as is. */
function Stat({ n }: { n: string }) {
  const m = n.match(/^([\d,]+)(.*)$/);
  if (!m) return <>{n}</>;
  const suffix = m[2];
  return <><CountUp value={Number(m[1].replace(/,/g, ""))} duration={1.6} format={(v) => Math.round(v).toLocaleString("en-US")} />{suffix}</>;
}

export default function Landing() {
  const [signedIn, setSignedIn] = useState(false);
  const toast = (useLocation().state as { toast?: string } | null)?.toast;
  const reduce = useReducedMotion();
  useEffect(() => { currentUser().then((u) => setSignedIn(!!u)); }, []);
  const market = useMarket();
  const { scrollY, scrollYProgress } = useScroll();
  const glowY = useTransform(scrollY, [0, 700], [0, reduce ? 0 : 140]);
  const mockY = useTransform(scrollY, [0, 700], [0, reduce ? 0 : -50]);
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
    <div className="w-full overflow-x-clip px-4 pb-8 sm:px-8 xl:px-14">
      {toast && <div role="status" className="mt-3 rounded-lg border border-emerald-400/30 bg-emerald-400/10 p-3 text-center text-sm text-up">{toast}</div>}
      {/* the only nav on this page */}
      <nav aria-label="Page sections" className="sticky top-0 z-30 -mx-4 border-b border-line bg-bg/95 px-4 py-2 sm:-mx-8 sm:px-8 xl:-mx-14 xl:px-14">
        <motion.div style={{ scaleX: scrollYProgress }} className="absolute inset-x-0 bottom-0 h-0.5 origin-left bg-gradient-to-r from-brand to-cyan-300" aria-hidden="true" />
        <div className="flex items-center gap-4 text-sm">
          <a href="#top" onClick={go("top")} className="flex items-center gap-2 text-lg font-bold text-brand"><Logo className="h-7 w-7" />RiskLens</a>
          <div className="ml-4 hidden gap-5 sm:flex">
            {NAV.map(([id, l]) => <a key={id} href={`#${id}`} onClick={go(id)} className={`rounded px-1 py-1 transition-colors hover:text-brand ${SOFT}`}>{l}</a>)}
          </div>
          <div className="ml-auto flex items-center gap-2">
            {signedIn ? <Link to="/portfolios" className="btn">My portfolios</Link> : (
              <>
                <button className="btn-ghost" onClick={signIn}>Sign in</button>
                <button className="btn hidden min-[420px]:inline-flex" onClick={signUp}>Create account</button>
              </>
            )}
          </div>
        </div>
        <div className="mt-1 flex gap-4 overflow-x-auto text-xs sm:hidden">
          {NAV.map(([id, l]) => <a key={id} href={`#${id}`} onClick={go(id)} className={`whitespace-nowrap py-1 ${SOFT}`}>{l}</a>)}
        </div>
      </nav>

      {/* 1. hero */}
      <section id="top" className="relative scroll-mt-20 py-12 md:py-20">
        <motion.div style={{ y: glowY, willChange: "transform" }} className="pointer-events-none absolute -left-40 -top-24 h-[34rem] w-[34rem] rounded-full bg-[radial-gradient(circle,rgba(47,192,166,.22),transparent_65%)]" aria-hidden="true" />
        <motion.div style={{ y: glowY, willChange: "transform" }} className="pointer-events-none absolute -right-32 top-10 h-[30rem] w-[30rem] rounded-full bg-[radial-gradient(circle,rgba(56,189,248,.16),transparent_65%)]" aria-hidden="true" />
        <div className="grid-bg pointer-events-none absolute inset-0 [mask-image:radial-gradient(ellipse_at_center,black,transparent_70%)]" aria-hidden="true" />
        <div className="relative mx-auto grid max-w-[1600px] items-center gap-10 lg:grid-cols-2 xl:gap-16">
          <motion.div className="space-y-5" initial={reduce ? false : { opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: [0.16, 1, 0.3, 1] }}>
            <span className="inline-flex items-center gap-2 rounded-full border border-brand/30 bg-brand/10 px-3 py-1 text-xs font-medium text-brand"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-brand" />Free risk analytics for Pakistan Stock Exchange investors</span>
            <h1 className="text-4xl font-extrabold leading-[1.08] tracking-tight md:text-6xl xl:text-7xl">
              See the risk in your PSX portfolio{" "}
              <span className="animate-drift bg-gradient-to-r from-[#2fc0a6] via-cyan-300 to-[#2fc0a6] bg-[length:200%_100%] bg-clip-text text-transparent">before the market shows it to you.</span>
            </h1>
            <p className="max-w-xl text-lg text-slate-300">Add your holdings and find out in rupees how much you could lose tomorrow, what a crash or a rupee slide would do, and which stock is quietly driving your risk.</p>
            <div className="flex flex-wrap gap-3">{cta()}</div>
            {!signedIn && <p className={`text-xs ${SOFT}`}>Sign-up needs only an email address; we send a verification code.</p>}
          </motion.div>
          <motion.div style={{ y: mockY, willChange: "transform" }}>
            <motion.div animate={reduce ? undefined : { y: [0, -10, 0] }} transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }} style={{ willChange: "transform" }}
              className="rounded-2xl border border-[#2a3c58] bg-surface/60 p-2 shadow-[0_30px_80px_-20px_rgba(47,192,166,.35)]"><DashboardMock /></motion.div>
          </motion.div>
        </div>
        <div className="relative mx-auto mt-12 max-w-[1600px] border-t border-line pt-6 text-sm text-slate-300">
          <p className={`mb-2 text-xs ${SOFT}`}>Built on AWS</p>
          <ul className="flex flex-wrap gap-2">{STACK.map((s) => <li key={s} className="rounded-full border border-line bg-white/5 px-3 py-1 text-xs">{s}</li>)}</ul>
          <p className="mt-3">10 years of PSX data: 15 blue-chip stocks, the KSE-100, gold and USD/PKR.</p>
        </div>
      </section>

      {/* live market */}
      <section aria-label="Market today" className="mx-auto grid max-w-[1500px] gap-4 py-6 md:grid-cols-[1fr_2fr] md:items-center">
        <Reveal>
          <h2 className="text-xl font-bold">The market, right now</h2>
          <p className={`mt-1 text-sm ${SOFT}`}>This card is public and live: the same data RiskLens uses for its regime label. Sign in to see how it touches your own holdings.</p>
        </Reveal>
        <Panel title="Market today" right={<RegimeBadge regime={market.data?.regime} />}>
          <Async q={market}>
            {(m) => !m.as_of ? <p className="text-sm">No price data loaded yet.</p> : (
              <div className="space-y-3 text-sm">
                <div>KSE-100 <b className="num text-lg">{m.kse100 ? Math.round(m.kse100.close).toLocaleString() : "-"}</b>
                  {m.kse100 && <span className={`num ml-2 ${m.kse100.change_pct >= 0 ? "text-up" : "text-down"}`}>{m.kse100.change_pct}%</span>}
                  <span className={`ml-2 text-xs ${SOFT}`}>as of {m.as_of}</span></div>
                <div className="grid grid-cols-2 gap-4">
                  {(["up", "down"] as const).map((k) => (
                    <div key={k}><div className="label mb-1">{k === "up" ? "Top gainers" : "Top decliners"}</div>
                      {m.top_movers[k].map((x: any) => <div key={x.ticker} className="flex justify-between border-b border-line/60 py-0.5"><span>{x.ticker}</span><span className={`num ${x.change_pct >= 0 ? "text-up" : "text-down"}`}>{x.change_pct}%</span></div>)}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Async>
        </Panel>
      </section>

      {/* 2. story */}
      <section id="story" className={SECTION} aria-labelledby="story-h">
        <Head eyebrow="A story you may recognise" title="Meet Ayesha" sub="Ayesha is a fictional investor. Her situation is a common one." />
        <h2 id="story-h" className="sr-only">Meet Ayesha</h2>
        <ol className="mx-auto max-w-[1500px] space-y-14">
          {STORY.map((c, i) => (
            <li key={c.n} className={`grid items-center gap-8 md:grid-cols-2 ${i % 2 ? "md:[&>div:first-child]:order-2" : ""}`}>
              <ScrollSlide className="space-y-3" from={i % 2 ? "right" : "left"}>
                <p className="flex items-center gap-2 text-sm font-medium text-brand"><IconBadge name={c.icon} />{c.tag}</p>
                <h3 className="text-xl font-bold md:text-2xl">{c.title}</h3>
                <p className="text-slate-300">{c.text}</p>
                <p className="rounded-lg border-l-4 border-brand bg-brand/5 px-3 py-2 text-sm font-medium">{c.solved}</p>
              </ScrollSlide>
              <ScrollSlide from={i % 2 ? "left" : "right"}>
                <div className="overflow-hidden rounded-2xl border border-line shadow-[0_0_40px_-12px_rgba(47,192,166,.35)]"><Scene n={c.n} /></div>
              </ScrollSlide>
            </li>
          ))}
        </ol>
        <p className={`mx-auto mt-12 max-w-2xl text-center text-sm ${SOFT}`}>Ayesha sleeps better because she knows her numbers, not because RiskLens promised her anything. It never predicts returns and it is an analytical tool, not investment advice.</p>
      </section>

      {/* 3. pains */}
      <section className={SECTION} aria-labelledby="pains-h">
        <Head eyebrow="Problem to solution" title="Six worries every PSX investor has" sub="And the RiskLens feature built for each." />
        <h2 id="pains-h" className="sr-only">Problems and solutions</h2>
        <ul className="mx-auto grid max-w-[1500px] gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {PAINS.map(([p, s, ic], i) => (
            <li key={p}><ScrollSlide from={i % 2 ? "right" : "left"} className="h-full"><div className={`${CARD} h-full`}>
              <IconBadge name={ic} />
              <p className="mt-3 font-semibold">{p}</p>
              <p className={`mt-1 text-sm ${SOFT}`}>{s}</p>
            </div></ScrollSlide></li>
          ))}
        </ul>
      </section>

      {/* 4. features */}
      <section id="features" className={SECTION} aria-labelledby="feat-h">
        <Head eyebrow="Features" title="Everything you need to understand your risk" sub="Built for end-of-day PSX data and the way Pakistani retail investors hold stocks." />
        <h2 id="feat-h" className="sr-only">Features</h2>
        <ul className="mx-auto grid max-w-[1500px] gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map((f, i) => (
            <li key={f.id}><ScrollSlide from={i % 2 ? "right" : "left"} className="h-full"><div className={`${CARD} h-full`}>
              <IconBadge name={f.icon} />
              <h3 className="mt-3 font-semibold">{f.title}</h3>
              <p className={`mt-1 text-sm ${SOFT}`}>{f.body}</p>
              <ul className="mt-3 space-y-1.5 text-sm">
                {f.bullets.map((b) => <li key={b} className="flex gap-2"><span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand" /><span>{b}</span></li>)}
              </ul>
            </div></ScrollSlide></li>
          ))}
        </ul>
      </section>

      {/* 5. how it works + architecture */}
      <section id="how" className={SECTION} aria-labelledby="how-h">
        <Head eyebrow="How it works" title="From CSV to clarity in three steps" />
        <h2 id="how-h" className="sr-only">How it works</h2>
        <ol className="mx-auto grid max-w-[1500px] gap-5 md:grid-cols-3">
          {STEPS.map(([t, d, ic], i) => (
            <li key={t}><ScrollSlide from={i % 2 ? "right" : "left"} className="h-full"><div className={`${CARD} h-full text-center`}>
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-brand/10 text-brand ring-1 ring-brand/30"><Icon d={ICONS[ic]} /></div>
              <p className="num mt-3 text-xs font-semibold text-brand">Step {i + 1}</p>
              <h3 className="text-lg font-bold">{t}</h3>
              <p className={`mt-1 text-sm ${SOFT}`}>{d}</p>
            </div></ScrollSlide></li>
          ))}
        </ol>
        <Reveal className="mx-auto mt-10 max-w-[1500px]">
          <div className="rounded-2xl border border-line bg-raised p-5 text-slate-300">
            <h3 className="font-semibold text-white">Under the hood</h3>
            <p className="mt-1 text-sm">A React app served from CloudFront talks to a FastAPI backend on an Application Load Balancer with Auto Scaling, backed by RDS PostgreSQL. A scheduled Lambda loads end-of-day prices, SQS queues the heavy jobs (nightly recompute, Monte Carlo), SageMaker serves the XGBoost forecasts, and Bedrock powers the what-if and narrative. The risk engine is plain numpy and pandas, covered by unit tests.</p>
            <ul className="mt-3 flex flex-wrap gap-2">{STACK.map((s) => <li key={s} className="rounded-full border border-line bg-white/5 px-3 py-1 text-xs">{s}</li>)}</ul>
          </div>
        </Reveal>
      </section>

      {/* 6. numbers */}
      <section aria-label="RiskLens in numbers" className="relative overflow-hidden rounded-3xl border border-line bg-gradient-to-r from-raised via-[#0d2a30] to-raised px-5 py-10 md:px-10">
        <ul className="relative mx-auto grid max-w-[1500px] grid-cols-2 gap-6 text-center md:grid-cols-3 lg:grid-cols-6">
          {STATS.map(([n, l]) => <li key={l}><div className="num text-3xl font-bold text-brand"><Stat n={n} /></div><div className="mt-1 text-xs text-slate-300">{l}</div></li>)}
        </ul>
      </section>

      {/* 7. FAQ */}
      <section id="faq" className={SECTION} aria-labelledby="faq-h">
        <Head eyebrow="FAQ" title="Questions you may have" />
        <h2 id="faq-h" className="sr-only">Frequently asked questions</h2>
        <div className="mx-auto max-w-5xl space-y-3">
          {FAQ.map(([q, a], i) => (
            <Reveal key={q} delay={i * 0.04}>
              <details className={`group ${GLASS} px-4 py-3 open:border-[#2c4a63]`}>
                <summary className="flex cursor-pointer list-none items-center justify-between gap-3 rounded font-medium">
                  {q}<span aria-hidden="true" className="text-xl text-brand transition-transform duration-200 group-open:rotate-45">+</span>
                </summary>
                <p className={`mt-2 text-sm ${SOFT}`}>{a}</p>
              </details>
            </Reveal>
          ))}
        </div>
      </section>

      {/* final CTA */}
      <Reveal>
        <section className="relative overflow-hidden rounded-3xl border border-brand/30 bg-gradient-to-br from-raised via-[#0b2a2d] to-raised px-5 py-14 text-center md:px-10">
          <div className="pointer-events-none absolute left-1/2 top-0 h-64 w-[36rem] -translate-x-1/2 rounded-full bg-[radial-gradient(ellipse,rgba(47,192,166,.22),transparent_65%)]" aria-hidden="true" />
          <h2 className="relative text-3xl font-bold tracking-tight md:text-4xl">Know your risk before the market tells you.</h2>
          <p className="relative mx-auto mt-3 max-w-xl text-slate-300">Import your holdings, see your numbers and stress-test the bad days. It is free and takes a few minutes.</p>
          <div className="relative mt-6 flex flex-wrap justify-center gap-3">{cta()}</div>
        </section>
      </Reveal>

      <div className={`mt-8 space-y-1 text-center text-xs ${SOFT}`}>
        <Disclaimer />
        <p>RiskLens uses end-of-day data and historical statistics. Past behaviour does not guarantee future results. Ayesha and the sample figures on this page are illustrative.</p>
      </div>
    </div>
  );
}
