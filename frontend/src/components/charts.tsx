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

export function Donut({ data }: { data: Record<string, number> }) {
  const an = useAnim();
  const rows = Object.entries(data).map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value);
  return (
    <div style={box}>
      <ResponsiveContainer>
        <PieChart>
          <Pie data={rows} dataKey="value" nameKey="name" innerRadius="55%" outerRadius="85%" paddingAngle={2} stroke="#0b1220" {...an}>
            {rows.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
          </Pie>
          <Tooltip {...tip} formatter={(v: number) => pct(v)} />
          <Legend wrapperStyle={{ fontSize: 12, color: AX }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export function WeightVsRisk({ rc }: { rc: Record<string, { weight: number; risk_share: number }> }) {
  const an = useAnim();
  const rows = Object.entries(rc).map(([t, v]) => ({ t, weight: v.weight * 100, risk: v.risk_share * 100 })).sort((a, b) => b.risk - a.risk);
  return (
    <div style={box}>
      <ResponsiveContainer>
        <BarChart data={rows}>
          {grid}
          <XAxis dataKey="t" {...axis} />
          <YAxis {...axis} unit="%" />
          <Tooltip {...tip} formatter={(v: number) => v.toFixed(1) + "%"} />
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

export function Line1({ data, x, y, label, unit, color = TEAL, percent = false }: { data: any[]; x: string; y: string; label: string; unit?: string; color?: string; percent?: boolean }) {
  const an = useAnim();
  return (
    <div style={box}>
      <ResponsiveContainer>
        <LineChart data={data}>
          {grid}
          <XAxis dataKey={x} {...axis} minTickGap={30} />
          <YAxis {...axis} unit={unit} tickFormatter={percent ? (v) => (v * 100).toFixed(0) : undefined} />
          <Tooltip {...tip} formatter={(v: number) => (percent ? pct(v) : Math.round(v).toLocaleString())} />
          <Line type="monotone" dataKey={y} name={label} stroke={color} dot={data.length < 40 ? { r: 3, fill: color, strokeWidth: 0 } : false} strokeWidth={2.5} {...an} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DrawdownChart({ data }: { data: { date: string; dd: number }[] }) {
  const an = useAnim();
  return (
    <div style={box}>
      <ResponsiveContainer>
        <AreaChart data={data}>
          <Defs id="ddg" c={DOWN} />
          {grid}
          <XAxis dataKey="date" {...axis} minTickGap={40} />
          <YAxis {...axis} tickFormatter={(v) => (v * 100).toFixed(0) + "%"} />
          <Tooltip {...tip} formatter={(v: number) => pct(v)} />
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
export function Fan({ data }: { data: { x: string; p10: number; p50: number; p90: number }[] }) {
  const an = useAnim();
  return (
    <div style={box}>
      <ResponsiveContainer>
        <AreaChart data={data}>
          {grid}
          <XAxis dataKey="x" {...axis} />
          <YAxis {...axis} domain={["auto", "auto"]} tickFormatter={(v) => (v / 1000).toFixed(0) + "k"} />
          <Tooltip {...tip} />
          <Area dataKey="p90" name="High (P90)" stroke={BLUE} strokeWidth={2} fill={BLUE} fillOpacity={0.18} {...an} />
          <Area dataKey="p50" name="Likely (P50)" stroke={TEAL} strokeWidth={2.5} fill={TEAL} fillOpacity={0.14} {...an} />
          <Area dataKey="p10" name="Low (P10)" stroke={DOWN} strokeWidth={2} fill="#0b1220" fillOpacity={1} {...an} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
