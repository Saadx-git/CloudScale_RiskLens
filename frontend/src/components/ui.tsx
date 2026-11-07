import { animate, motion, useReducedMotion, useScroll, useTransform } from "framer-motion";
import { ButtonHTMLAttributes, ReactNode, useEffect, useId, useRef, useState } from "react";
import { ApiError } from "../lib/api";

export type Tone = "up" | "down" | "warn" | "neutral" | "brand";
const TONE_TEXT: Record<Tone, string> = { up: "text-up", down: "text-down", warn: "text-warn", brand: "text-brand", neutral: "text-ink" };

export const Skeleton = ({ h = 16, w = "100%" }: { h?: number; w?: number | string }) => (
  <div className="skeleton" style={{ height: h, width: w }} aria-hidden="true" />
);

/** Counts from 0 to `value` once on mount/change; renders the final value at once under reduced motion. */
export function CountUp({ value, format = (n: number) => n.toLocaleString(), duration = 1.1 }: { value: number; format?: (n: number) => string; duration?: number }) {
  const reduce = useReducedMotion();
  const [shown, setShown] = useState(reduce ? value : 0);
  useEffect(() => {
    if (reduce) { setShown(value); return; }
    const c = animate(0, value, { duration, ease: [0.16, 1, 0.3, 1], onUpdate: setShown });
    return () => c.stop();
  }, [value, reduce, duration]);
  return <>{format(shown)}</>;
}

const reveal = { hidden: { opacity: 0, y: 18 }, show: { opacity: 1, y: 0, x: 0, scale: 1 } };
const START = { up: { opacity: 0, y: 48, scale: 0.97 }, left: { opacity: 0, x: -64 }, right: { opacity: 0, x: 64 } };

/** Scroll-triggered reveal (slides up, or in from the left/right); `delay` staggers siblings. Transform + opacity only, so it stays on the GPU. */
export function Reveal({ children, delay = 0, className = "", from = "up" }: { children: ReactNode; delay?: number; className?: string; from?: keyof typeof START }) {
  return (
    <motion.div className={className} variants={{ hidden: START[from], show: reveal.show }} initial="hidden" whileInView="show"
      viewport={{ once: true, amount: 0.15 }} transition={{ duration: 0.75, delay, ease: [0.16, 1, 0.3, 1] }} style={{ willChange: "transform, opacity" }}>
      {children}
    </motion.div>
  );
}

/** Scroll-scrubbed side slide: x/opacity follow scroll progress from off-side into place (scrolling back slides it out). Static under reduced motion. */
export function ScrollSlide({ children, from = "left", className = "" }: { children: ReactNode; from?: "left" | "right"; className?: string }) {
  const reduce = useReducedMotion();
  const ref = useRef<HTMLDivElement>(null);
  // finish when the card's top is 30% up the viewport (not its centre), so the last cards on a page also land fully
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "start 0.7"] });
  const x = useTransform(scrollYProgress, [0, 1], [from === "left" ? -160 : 160, 0], { clamp: true });
  const opacity = useTransform(scrollYProgress, [0, 1], [0, 1], { clamp: true });
  if (reduce) return <div className={className}>{children}</div>;
  return (
    <div ref={ref} className={`overflow-x-clip ${className}`}>
      <motion.div style={{ x, opacity, willChange: "transform, opacity" }}>{children}</motion.div>
    </div>
  );
}

export function Panel({ title, children, right, className = "", delay = 0 }: { title?: string; children: ReactNode; right?: ReactNode; className?: string; delay?: number }) {
  return (
    <motion.section
      className={`card group relative min-w-0 transition-[border-color,box-shadow] duration-300 hover:border-[#2c4a63] hover:shadow-[0_0_32px_-8px_rgba(47,192,166,.35)] ${className}`}
      variants={reveal} initial="hidden" whileInView="show" viewport={{ once: true, margin: "0px 0px -6% 0px" }}
      whileHover={{ y: -2 }} transition={{ duration: 0.45, delay, ease: [0.16, 1, 0.3, 1] }}
    >
      {(title || right) && (
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          {right}
        </div>
      )}
      {children}
    </motion.section>
  );
}
export const Card = Panel;

export function PageHeader({ title, sub, right }: { title: ReactNode; sub?: ReactNode; right?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="bg-gradient-to-r from-white via-[#c9f4ec] to-brand bg-clip-text text-2xl font-bold tracking-tight text-transparent">{title}</h1>
        {sub && <div className="mt-1 text-sm text-ink-soft">{sub}</div>}
      </div>
      {right && <div className="flex flex-wrap items-center gap-2">{right}</div>}
    </div>
  );
}

export function Button({ variant = "primary", className = "", ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" }) {
  const c = variant === "primary" ? "btn" : variant === "ghost" ? "btn-ghost" : "btn-danger";
  return <button {...p} className={`${c} ${className}`} />;
}

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  const t: Record<Tone, string> = {
    up: "border-emerald-400/30 bg-emerald-400/10 text-up", down: "border-red-400/30 bg-red-400/10 text-down",
    warn: "border-amber-400/30 bg-amber-400/10 text-warn", brand: "border-brand/30 bg-brand/10 text-brand", neutral: "border-[#2a3c58] bg-white/5 text-ink-soft",
  };
  return <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${t[tone]}`}>{children}</span>;
}

const REGIME: Record<string, Tone> = { calm: "up", volatile: "warn", stressed: "down" };
export const RegimeBadge = ({ regime }: { regime?: string | null }) => (regime ? <Badge tone={REGIME[regime] ?? "neutral"}>{regime}</Badge> : null);

/** KPI tile: the number counts up; `tone` colors it for gains/losses. */
export function StatTile({ label, value, format, sub, tone = "neutral", delay = 0 }: { label: string; value: number | null | undefined; format: (n: number) => string; sub?: string; tone?: Tone; delay?: number }) {
  return (
    <Reveal delay={delay} className="h-full">
      <motion.div whileHover={{ y: -3 }} className="card relative h-full overflow-hidden transition-[border-color,box-shadow] duration-300 hover:border-[#2c4a63] hover:shadow-[0_0_28px_-6px_rgba(47,192,166,.4)]">
        <div className="pointer-events-none absolute -right-8 -top-8 h-24 w-24 rounded-full bg-[radial-gradient(circle,rgba(47,192,166,.16),transparent_70%)]" aria-hidden="true" />
        <div className="label">{label}</div>
        <div className={`mt-1.5 truncate font-mono text-xl font-semibold tabular-nums ${TONE_TEXT[tone]}`}>
          {value == null ? "-" : <CountUp value={value} format={format} />}
        </div>
        {sub && <div className="mt-0.5 text-xs text-ink-soft">{sub}</div>}
      </motion.div>
    </Reveal>
  );
}

/** Table with a sticky header, zebra rows and right-aligned numerics; scrolls inside its own container. */
export function Table({ children, left = false, maxH = "28rem" }: { children: ReactNode; left?: boolean; maxH?: string }) {
  return (
    <div className="scroll-x rounded-lg border border-line" style={{ maxHeight: maxH }}>
      <table className={`t ${left ? "t-left" : ""}`}>{children}</table>
    </div>
  );
}

export function Tabs<T extends string | number>({ tabs, value, onChange, label }: { tabs: { id: T; label: string }[]; value: T; onChange: (v: T) => void; label: string }) {
  const gid = useId();
  const move = (e: React.KeyboardEvent, i: number) => {
    const n = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : null;
    if (n == null) return;
    const t = tabs[(n + tabs.length) % tabs.length];
    onChange(t.id);
    (e.currentTarget.parentElement?.children[(n + tabs.length) % tabs.length] as HTMLElement | undefined)?.focus();
  };
  return (
    <div role="tablist" aria-label={label} className="inline-flex max-w-full overflow-x-auto rounded-lg border border-line bg-surface p-0.5">
      {tabs.map((t, i) => {
        const on = t.id === value;
        return (
          <button key={String(t.id)} role="tab" aria-selected={on} tabIndex={on ? 0 : -1} onClick={() => onChange(t.id)} onKeyDown={(e) => move(e, i)}
            className={`relative whitespace-nowrap rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${on ? "text-[#04120f]" : "text-ink-soft hover:text-ink"}`}>
            {on && <motion.span layoutId={`tab-${gid}`} className="absolute inset-0 rounded-md bg-gradient-to-br from-brand to-cyan-300" transition={{ type: "spring", stiffness: 400, damping: 32 }} />}
            <span className="relative">{t.label}</span>
          </button>
        );
      })}
    </div>
  );
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-[#2a3c58] px-4 py-8 text-center">
      <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-brand/10 text-brand" aria-hidden="true">
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"><path d="M4 19V5M4 19h16M8 15l3-4 3 2 4-6" /></svg>
      </div>
      <p className="font-medium">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-md text-sm text-ink-soft">{children}</div>}
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function ErrorBox({ error, retry }: { error: unknown; retry?: () => void }) {
  const msg = error instanceof ApiError ? error.message : String(error);
  return (
    <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg border border-red-400/40 bg-red-400/10 p-3 text-sm text-red-200">
      <span className="min-w-0 break-words">{msg}</span>
      {retry && <button className="btn-danger !py-1 text-xs" onClick={retry}>Retry</button>}
    </div>
  );
}

/** Wraps a react-query result: skeleton while loading, inline error with retry, then the content. */
export function Async<T>({ q, children, rows = 3 }: { q: { data?: T; isLoading: boolean; error: unknown; refetch: () => void }; children: (d: T) => ReactNode; rows?: number }) {
  if (q.isLoading)
    return (
      <div className="space-y-2" role="status" aria-label="Loading">
        {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} h={18} w={`${92 - i * 12}%`} />)}
      </div>
    );
  if (q.error) return <ErrorBox error={q.error} retry={q.refetch} />;
  return <>{children(q.data as T)}</>;
}

export const Disclaimer = () => <p className="text-xs text-ink-soft">Analytical output, not investment advice.</p>;
