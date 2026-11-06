import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { PALETTE, pct } from "../lib/format";

const box = { width: "100%", height: 260 };

export function Donut({ data }: { data: Record<string, number> }) {
  const rows = Object.entries(data).map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value);
  return (
    <div style={box}>
      <ResponsiveContainer>
        <PieChart>
          <Pie data={rows} dataKey="value" nameKey="name" innerRadius="55%" outerRadius="85%" paddingAngle={1}>
            {rows.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
          </Pie>
          <Tooltip formatter={(v: number) => pct(v)} />
          <Legend />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}

export function WeightVsRisk({ rc }: { rc: Record<string, { weight: number; risk_share: number }> }) {
  const rows = Object.entries(rc).map(([t, v]) => ({ t, weight: v.weight * 100, risk: v.risk_share * 100 })).sort((a, b) => b.risk - a.risk);
  return (
    <div style={box}>
      <ResponsiveContainer>
        <BarChart data={rows}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
          <XAxis dataKey="t" fontSize={11} />
          <YAxis fontSize={11} unit="%" />
          <Tooltip formatter={(v: number) => v.toFixed(1) + "%"} />
          <Legend />
          <Bar dataKey="weight" name="Share of money" fill="#2f7fd1" />
          <Bar dataKey="risk" name="Share of risk" fill="#b4476b" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Heatmap({ tickers, matrix }: { tickers: string[]; matrix: number[][] }) {
  const color = (v: number) => (v >= 0 ? `rgba(11,107,92,${Math.min(1, Math.abs(v))})` : `rgba(180,71,107,${Math.min(1, Math.abs(v))})`);
  return (
    <div className="overflow-x-auto">
      <div className="inline-grid gap-px text-[10px]" style={{ gridTemplateColumns: `auto repeat(${tickers.length}, 28px)` }}>
        <div />
        {tickers.map((t) => <div key={t} className="truncate text-center" title={t}>{t.slice(0, 4)}</div>)}
        {tickers.map((r, i) => (
          <div key={r} className="contents">
            <div className="pr-1 text-right">{r}</div>
            {tickers.map((c, j) => (
              <div key={c} title={`${r}/${c}: ${matrix[i][j].toFixed(2)}`} className="h-7 w-7" style={{ background: color(matrix[i][j]) }} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export function Line1({ data, x, y, label, unit, color = "#0b6b5c", percent = false }: { data: any[]; x: string; y: string; label: string; unit?: string; color?: string; percent?: boolean }) {
  return (
    <div style={box}>
      <ResponsiveContainer>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
          <XAxis dataKey={x} fontSize={11} minTickGap={30} />
          <YAxis fontSize={11} unit={unit} tickFormatter={percent ? (v) => (v * 100).toFixed(0) : undefined} />
          <Tooltip formatter={(v: number) => (percent ? pct(v) : Math.round(v).toLocaleString())} />
          <Line type="monotone" dataKey={y} name={label} stroke={color} dot={data.length < 40} strokeWidth={2} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function DrawdownChart({ data }: { data: { date: string; dd: number }[] }) {
  return (
    <div style={box}>
      <ResponsiveContainer>
        <AreaChart data={data}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
          <XAxis dataKey="date" fontSize={11} minTickGap={40} />
          <YAxis fontSize={11} tickFormatter={(v) => (v * 100).toFixed(0) + "%"} />
          <Tooltip formatter={(v: number) => pct(v)} />
          <Area type="monotone" dataKey="dd" name="Drawdown" stroke="#b4476b" fill="#b4476b" fillOpacity={0.25} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Histogram({ counts, edges, marks }: { counts: number[]; edges: number[]; marks?: { label: string; value: number }[] }) {
  const rows = counts.map((c, i) => ({ loss: Math.round((edges[i] + edges[i + 1]) / 2), count: c }));
  return (
    <div style={box}>
      <ResponsiveContainer>
        <BarChart data={rows}>
          <XAxis dataKey="loss" fontSize={11} tickFormatter={(v) => (v / 1000).toFixed(0) + "k"} minTickGap={30} />
          <YAxis fontSize={11} />
          <Tooltip />
          <Bar dataKey="count" fill="#2f7fd1" />
        </BarChart>
      </ResponsiveContainer>
      {marks && <p className="text-xs text-ink-soft">{marks.map((m) => `${m.label}: Rs ${Math.round(m.value).toLocaleString()}`).join("  |  ")}</p>}
    </div>
  );
}

/** Forecast band: P10 / P50 / P90 per day-step as a shaded range. */
export function Fan({ data }: { data: { x: string; p10: number; p50: number; p90: number }[] }) {
  return (
    <div style={box}>
      <ResponsiveContainer>
        <AreaChart data={data}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
          <XAxis dataKey="x" fontSize={11} />
          <YAxis fontSize={11} domain={["auto", "auto"]} tickFormatter={(v) => (v / 1000).toFixed(0) + "k"} />
          <Tooltip />
          <Area dataKey="p90" name="High (P90)" stroke="#2f7fd1" fill="#2f7fd1" fillOpacity={0.15} />
          <Area dataKey="p50" name="Likely (P50)" stroke="#0b6b5c" fill="#0b6b5c" fillOpacity={0.1} />
          <Area dataKey="p10" name="Low (P10)" stroke="#b4476b" fill="var(--card)" fillOpacity={1} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
