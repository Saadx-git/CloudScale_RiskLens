import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useReducedMotion } from "framer-motion";
import { PALETTE, pct } from "../lib/format";

const AX = "#8da2bd", GRID = "#1c2a40", DOWN = "#f87171", TEAL = "#2fc0a6", BLUE = "#38bdf8";
const axis = { fontSize: 11, stroke: AX, tickLine: false, axisLine: { stroke: GRID } } as const;
const tip = { contentStyle: { background: "#0b1220", border: "1px solid #2a3c58", borderRadius: 8, fontSize: 12, color: "#e6edf7" }, labelStyle: { color: AX }, itemStyle: { color: "#e6edf7" }, cursor: { fill: "rgba(47,192,166,.08)", stroke: "#2a3c58" } };
const grid = <CartesianGrid strokeDasharray="3 3" stroke={GRID} vertical={false} />;
/** Draw-in animation for every series; off under prefers-reduced-motion. */
const useAnim = () => { const r = useReducedMotion(); return { isAnimationActive: !r, animationDuration: 1200, animationEasing: "ease-out" as const }; };
const Defs = ({ id, c }: { id: string; c: string }) => (
  <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={c} stopOpacity={0.45} /><stop offset="100%" stopColor={c} stopOpacity={0.02} /></linearGradient></defs>
);

const box = { width: "100%", height: 260 };
const hb = (h?: number) => (h ? { width: "100%", height: h } : box);

export function Donut({ data, height }: { data: Record<string, number>; height?: number }) {
  const an = useAnim();
  const rows = Object.entries(data).map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value);
  return (
    <div style={hb(height)}>
      <ResponsiveContainer>
        <PieChart>
          <Pie data={rows} dataKey="value" nameKey="name" innerRadius="55%" outerRadius="85%" paddingAngle={2} stroke="#0b1220" {...an}>
            {rows.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
          </Pie>
          <Tooltip {...tip} formatter={(v: number) => pct(v)} />
          <Legend layout="vertical" align="right" verticalAlign="middle" wrapperStyle={{ fontSize: 12, color: AX }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export function WeightVsRisk({ rc, height }: { rc: Record<string, { weight: number; risk_share: number }>; height?: number }) {
  const an = useAnim();
  const rows = Object.entries(rc).map(([t, v]) => ({ t, weight: v.weight * 100, risk: v.risk_share * 100 })).sort((a, b) => b.risk - a.risk);
  return (
    <div style={hb(height)}>
      <ResponsiveContainer>
        <BarChart data={rows}>
          {grid}
          <XAxis dataKey="t" {...axis} />
          <YAxis {...axis} unit="%" tickCount={7} />
          <Tooltip {...tip} formatter={(v: number, n: string) => [v.toFixed(2) + "%", n]} labelFormatter={(l) => `Holding ${l}`} />
          <Legend wrapperStyle={{ fontSize: 12, color: AX }} />
          <Bar dataKey="weight" name="Share of money" fill={BLUE} radius={[4, 4, 0, 0]} {...an} />
          <Bar dataKey="risk" name="Share of risk" fill="#f472b6" radius={[4, 4, 0, 0]} {...an} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Heatmap({ tickers, matrix }: { tickers: string[]; matrix: number[][] }) {
  const color = (v: number) => (v >= 0 ? `rgba(47,192,166,${Math.min(1, Math.abs(v))})` : `rgba(248,113,113,${Math.min(1, Math.abs(v))})`);
  return (
    <div className="overflow-x-auto">
      <div className="inline-grid gap-px font-mono text-[10px] text-ink-soft" style={{ gridTemplateColumns: `auto repeat(${tickers.length}, 28px)` }}>
        <div />
        {tickers.map((t) => <div key={t} className="truncate text-center" title={t}>{t.slice(0, 4)}</div>)}
        {tickers.map((r, i) => (
          <div key={r} className="contents">
            <div className="pr-1 text-right">{r}</div>
            {tickers.map((c, j) => (
              <div key={c} title={`${r}/${c}: ${matrix[i][j].toFixed(2)}`} className="h-7 w-7 rounded-sm" style={{ background: color(matrix[i][j]) }} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export function Line1({ data, x, y, label, unit, color = TEAL, percent = false, height }: { data: any[]; x: string; y: string; label: string; unit?: string; color?: string; percent?: boolean; height?: number }) {
  const an = useAnim();
  return (
    <div style={hb(height)}>
      <ResponsiveContainer>
        <LineChart data={data}>
          {grid}
          <XAxis dataKey={x} {...axis} minTickGap={18} />
          <YAxis {...axis} tickCount={7} unit={unit} tickFormatter={percent ? (v) => (v * 100).toFixed(0) : undefined} />
          <Tooltip {...tip} formatter={(v: number) => [percent ? pct(v) : Math.round(v).toLocaleString(), label]} labelFormatter={(l) => `Date ${l}`} />
          <Line type="monotone" dataKey={y} name={label} stroke={color} dot={data.length < 40 ? { r: 3, fill: color, strokeWidth: 0 } : false} strokeWidth={2.5} {...an} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DrawdownChart({ data, height }: { data: { date: string; dd: number }[]; height?: number }) {
  const an = useAnim();
  return (
    <div style={hb(height)}>
      <ResponsiveContainer>
        <AreaChart data={data}>
          <Defs id="ddg" c={DOWN} />
          {grid}
          <XAxis dataKey="date" {...axis} minTickGap={24} />
          <YAxis {...axis} tickFormatter={(v) => (v * 100).toFixed(0) + "%"} />
          <Tooltip {...tip} formatter={(v: number) => [pct(v, 2), "Drawdown"]} labelFormatter={(l) => `Date ${l}`} />
          <Area type="monotone" dataKey="dd" name="Drawdown" stroke={DOWN} strokeWidth={2} fill="url(#ddg)" {...an} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Histogram({ counts, edges, marks }: { counts: number[]; edges: number[]; marks?: { label: string; value: number }[] }) {
  const an = useAnim();
  const rows = counts.map((c, i) => ({ loss: Math.round((edges[i] + edges[i + 1]) / 2), count: c }));
  return (
    <div style={box}>
      <ResponsiveContainer>
        <BarChart data={rows}>
          {grid}
          <XAxis dataKey="loss" {...axis} tickFormatter={(v) => (v / 1000).toFixed(0) + "k"} minTickGap={30} />
          <YAxis {...axis} />
          <Tooltip {...tip} />
          <Bar dataKey="count" fill={BLUE} radius={[3, 3, 0, 0]} {...an} />
        </BarChart>
      </ResponsiveContainer>
      {marks && <p className="num mt-1 text-xs text-ink-soft">{marks.map((m) => `${m.label}: Rs ${Math.round(m.value).toLocaleString()}`).join("  |  ")}</p>}
    </div>
  );
}

/** Forecast band: P10 / P50 / P90 per day-step as a shaded range. */
export function Fan({ data, height }: { data: { x: string; p10: number; p50: number; p90: number }[]; height?: number }) {
  const an = useAnim();
  return (
    <div style={hb(height)}>
      <ResponsiveContainer>
        <AreaChart data={data}>
          {grid}
          <XAxis dataKey="x" {...axis} />
          <YAxis {...axis} domain={["auto", "auto"]} tickCount={7} tickFormatter={(v) => (v / 1000).toFixed(0) + "k"} />
          <Tooltip {...tip} formatter={(v: number, n: string) => [`Rs ${Math.round(v).toLocaleString("en-PK")}`, n]} />
          <Legend wrapperStyle={{ fontSize: 12, color: AX }} />
          <Area dataKey="p90" name="High (P90)" stroke={BLUE} strokeWidth={2} fill={BLUE} fillOpacity={0.18} {...an} />
          <Area dataKey="p50" name="Likely (P50)" stroke={TEAL} strokeWidth={2.5} fill={TEAL} fillOpacity={0.14} {...an} />
          <Area dataKey="p10" name="Low (P10)" stroke={DOWN} strokeWidth={2} fill="#0b1220" fillOpacity={1} {...an} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Grouped bars: one category per row key, one bar per series. Values are plain numbers (caller pre-scales). */
export function GroupBars({ data, x, series, unit = "%", height = 280 }: { data: any[]; x: string; series: { key: string; name: string; color: string }[]; unit?: string; height?: number }) {
  const an = useAnim();
  return (
    <div style={hb(height)}>
      <ResponsiveContainer>
        <BarChart data={data}>
          {grid}
          <XAxis dataKey={x} {...axis} interval={0} />
          <YAxis {...axis} unit={unit} tickCount={7} />
          <Tooltip {...tip} formatter={(v: number, n: string) => [v.toFixed(2) + unit, n]} />
          <Legend wrapperStyle={{ fontSize: 12, color: AX }} />
          {series.map((s) => <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} radius={[3, 3, 0, 0]} {...an} />)}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Horizontal range bar: P10..P90 band, P50 tick, optional marker (last price or realized). Pure CSS, no animation cost. */
export function RangeBar({ lo, mid, hi, mark, markLabel = "Actual", scaleLo, scaleHi }: { lo: number; mid: number; hi: number; mark?: number | null; markLabel?: string; scaleLo?: number; scaleHi?: number }) {
  const vals = [lo, mid, hi, ...(mark != null ? [mark] : [])];
  const a = scaleLo ?? Math.min(...vals), b = scaleHi ?? Math.max(...vals);
  const pad = (b - a) * 0.08 || 1, A = a - pad, B = b + pad;
  const at = (v: number) => `${(((v - A) / (B - A)) * 100).toFixed(2)}%`;
  const inside = mark != null && mark >= lo && mark <= hi;
  return (
    <div className="relative h-5 min-w-[96px]" role="img" aria-label={`Range ${lo.toFixed(2)} to ${hi.toFixed(2)}, likely ${mid.toFixed(2)}${mark != null ? `, ${markLabel} ${mark.toFixed(2)}` : ""}`}>
      <div className="absolute top-1/2 h-1 w-full -translate-y-1/2 rounded bg-white/5" />
      <div className="absolute top-1/2 h-2 -translate-y-1/2 rounded bg-brand/30" style={{ left: at(lo), width: `calc(${at(hi)} - ${at(lo)})` }} />
      <div className="absolute top-0.5 h-4 w-0.5 bg-brand" style={{ left: at(mid) }} title="Likely (P50)" />
      {mark != null && <div className={`absolute top-0 h-5 w-1 rounded ${inside ? "bg-up" : "bg-down"}`} style={{ left: at(mark) }} title={`${markLabel}: ${mark.toFixed(2)}`} />}
    </div>
  );
}
