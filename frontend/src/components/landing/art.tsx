// Inline SVG illustrations for the landing page. All numbers are illustrative sample data.
import type { ReactNode } from "react";

const T = "#2fc0a6", N = "#0f2a43", R = "#ef6a5b", A = "#f2b84b";

export function Icon({ d, className = "h-6 w-6" }: { d: ReactNode; className?: string }) {
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">{d}</svg>;
}

export const ICONS: Record<string, ReactNode> = {
  gauge: <><path d="M4 16a8 8 0 1 1 16 0" /><path d="m12 16 4-5" /><circle cx="12" cy="16" r="1" /></>,
  bolt: <path d="M13 3 5 14h6l-1 7 8-11h-6z" />,
  chat: <><path d="M4 5h16v11H9l-5 4z" /><path d="M8 9h8M8 12h5" /></>,
  trend: <><path d="M3 17l6-6 4 4 8-9" /><path d="M15 6h6v6" /></>,
  check: <><path d="M4 12l5 5L20 6" /></>,
  bell: <><path d="M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15z" /><path d="M10 21h4" /></>,
  doc: <><path d="M7 3h8l4 4v14H7z" /><path d="M14 3v5h5M10 13h6M10 17h6" /></>,
  globe: <><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18" /></>,
  pie: <><path d="M12 3v9h9" /><path d="M20.5 15A9 9 0 1 1 9 3.5" /></>,
  lock: <><rect x="5" y="11" width="14" height="10" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></>,
  upload: <><path d="M12 16V4M7 9l5-5 5 5" /><path d="M4 16v4h16v-4" /></>,
  grid: <><rect x="4" y="4" width="7" height="7" /><rect x="13" y="4" width="7" height="7" /><rect x="4" y="13" width="7" height="7" /><rect x="13" y="13" width="7" height="7" /></>,
  moon: <path d="M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10z" />,
  wallet: <><path d="M4 7h15a1 1 0 0 1 1 1v11H5a1 1 0 0 1-1-1z" /><path d="M4 7V5h12v2M16 13h2" /></>,
  list: <><path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01" /></>,
  flask: <><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3" /></>,
  back: <><path d="M3 12a9 9 0 1 0 3-6.7L3 8" /><path d="M3 3v5h5M12 8v4l3 2" /></>,
  shield: <path d="M12 3 5 6v6c0 4 3 7 7 9 4-2 7-5 7-9V6z" />,
  chevron: <path d="m9 6 6 6-6 6" />,
  more: <><circle cx="5" cy="12" r="1.2" /><circle cx="12" cy="12" r="1.2" /><circle cx="19" cy="12" r="1.2" /></>,
  logout: <><path d="M9 4H5v16h4M15 8l4 4-4 4M19 12H9" /></>,
  user: <><circle cx="12" cy="8" r="4" /><path d="M4 21c1-4 4-6 8-6s7 2 8 6" /></>,
};

/** Hero preview: VaR gauge, allocation donut and forecast fan chart. */
export function DashboardMock() {
  const donut = [[38, T], [26, "#3b82c4"], [20, A], [16, "#8b9bb0"]] as const;
  let acc = 0;
  const C = 2 * Math.PI * 28;
  return (
    <svg viewBox="0 0 520 360" className="h-auto w-full" role="img" aria-label="Illustrative preview of the RiskLens dashboard with a VaR gauge, allocation donut and forecast fan chart">
      <rect width="520" height="360" rx="16" fill="#0b1f33" />
      <rect x="0" y="0" width="520" height="34" rx="16" fill="#12304c" /><rect y="18" width="520" height="16" fill="#12304c" />
      {[R, A, T].map((c, i) => <circle key={c} cx={20 + i * 16} cy="17" r="4.5" fill={c} />)}
      <text x="260" y="21" textAnchor="middle" fontSize="11" fill="#9fb4c8">My PSX portfolio (sample)</text>
      {/* gauge */}
      <g transform="translate(18 48)">
        <rect width="156" height="150" rx="12" fill="#12304c" />
        <text x="14" y="22" fontSize="10" fill="#9fb4c8">1-day VaR (95%)</text>
        <path d="M28 112a50 50 0 0 1 100 0" fill="none" stroke="#244767" strokeWidth="12" strokeLinecap="round" />
        <path d="M28 112a50 50 0 0 1 72-45" fill="none" stroke={T} strokeWidth="12" strokeLinecap="round" />
        <text x="78" y="104" textAnchor="middle" fontSize="20" fontWeight="700" fill="#fff">Rs 42,300</text>
        <text x="78" y="124" textAnchor="middle" fontSize="10" fill="#9fb4c8">2.1% of portfolio</text>
        <text x="78" y="140" textAnchor="middle" fontSize="9" fill={A}>illustrative</text>
      </g>
      {/* donut */}
      <g transform="translate(184 48)">
        <rect width="156" height="150" rx="12" fill="#12304c" />
        <text x="14" y="22" fontSize="10" fill="#9fb4c8">Allocation</text>
        <g transform="translate(78 84) rotate(-90)">
          {donut.map(([p, c]) => { const el = <circle key={c} r="28" fill="none" stroke={c} strokeWidth="14" strokeDasharray={`${(p / 100) * C} ${C}`} strokeDashoffset={-(acc / 100) * C} />; acc += p; return el; })}
        </g>
        <text x="78" y="88" textAnchor="middle" fontSize="11" fontWeight="700" fill="#fff">4 sectors</text>
        <text x="78" y="140" textAnchor="middle" fontSize="9" fill={A}>illustrative</text>
      </g>
      {/* stats */}
      <g transform="translate(350 48)">
        <rect width="152" height="150" rx="12" fill="#12304c" />
        {[["Volatility", "18.4%"], ["Max drawdown", "-14.2%"], ["Beta vs KSE-100", "0.92"], ["HHI", "0.21"]].map(([k, v], i) => (
          <g key={k} transform={`translate(14 ${30 + i * 28})`}><text fontSize="9.5" fill="#9fb4c8">{k}</text><text y="14" fontSize="14" fontWeight="700" fill="#fff">{v}</text></g>
        ))}
      </g>
      {/* fan chart */}
      <g transform="translate(18 210)">
        <rect width="484" height="132" rx="12" fill="#12304c" />
        <text x="14" y="22" fontSize="10" fill="#9fb4c8">Portfolio value: last year and 21-day forecast range (P10 / P50 / P90)</text>
        <path d="M16 100 L60 92 L100 98 L140 80 L180 84 L220 66 L260 70 L300 56" fill="none" stroke="#cfe3f3" strokeWidth="2" />
        <path d="M300 56 L380 36 L468 22 L468 100 L380 78 Z" fill={T} opacity=".22" />
        <path d="M300 56 L380 56 L468 58" fill="none" stroke={T} strokeWidth="2" strokeDasharray="4 3" />
        <path d="M300 56 L380 36 L468 22 M300 56 L380 78 L468 100" fill="none" stroke={T} strokeWidth="1" opacity=".7" />
        <text x="470" y="122" textAnchor="end" fontSize="9" fill={A}>illustrative sample data</text>
      </g>
    </svg>
  );
}

/** Small scene for each story chapter. */
export function Scene({ n }: { n: 1 | 2 | 3 | 4 | 5 }) {
  const bg = <rect width="240" height="150" rx="14" fill="#12304c" />;
  return (
    <svg viewBox="0 0 240 150" className="h-auto w-full" role="img" aria-label={`Illustration for chapter ${n}`}>
      {bg}
      {n === 1 && <>
        {["OGDC", "PPL", "HBL", "LUCK"].map((t, i) => (
          <g key={t} transform={`translate(${16 + i * 54} 30)`}><rect width="46" height="30" rx="6" fill="#1d4466" /><text x="23" y="19" textAnchor="middle" fontSize="10" fontWeight="700" fill="#fff">{t}</text></g>
        ))}
        <path d="M16 118 L56 108 L96 112 L130 96 L158 70 L184 120 L224 128" fill="none" stroke={R} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        <text x="16" y="82" fontSize="10" fill="#9fb4c8">Looks diversified. Is it?</text>
        <circle cx="184" cy="120" r="5" fill={R} /><text x="190" y="108" fontSize="10" fill={R}>shock</text>
      </>}
      {n === 2 && <>
        <rect x="22" y="26" width="86" height="100" rx="8" fill="#1d4466" />
        {[0, 1, 2, 3, 4].map((i) => <rect key={i} x="32" y={40 + i * 17} width={i === 0 ? 40 : 66} height="7" rx="3" fill={i === 0 ? A : "#3b6385"} />)}
        <path d="M118 76h50m-10-10 10 10-10 10" fill="none" stroke={T} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
        <g transform="translate(176 40)"><circle cx="24" cy="30" r="22" fill="none" stroke={T} strokeWidth="9" strokeDasharray="60 80" /><circle cx="24" cy="30" r="22" fill="none" stroke="#3b82c4" strokeWidth="9" strokeDasharray="40 100" strokeDashoffset="-60" /></g>
        <text x="120" y="142" textAnchor="middle" fontSize="10" fill="#9fb4c8">holdings.csv, about 30 seconds</text>
      </>}
      {n === 3 && <>
        <text x="18" y="28" fontSize="10" fill="#9fb4c8">Share of money vs share of risk</text>
        {[["OGDC", 22, 38], ["PPL", 20, 31], ["HBL", 28, 17], ["LUCK", 30, 14]].map(([t, m, r], i) => (
          <g key={t as string} transform={`translate(18 ${40 + i * 26})`}>
            <text y="9" fontSize="9" fill="#fff">{t}</text>
            <rect x="34" width={(m as number) * 4} height="7" rx="3" fill="#3b6385" />
            <rect x="34" y="10" width={(r as number) * 4} height="7" rx="3" fill={(r as number) > 30 ? R : T} />
          </g>
        ))}
        <text x="222" y="142" textAnchor="end" fontSize="9" fill={A}>illustrative</text>
      </>}
      {n === 4 && <>
        {[["KSE-100 -15%", 22], ["Rupee -25%", 52], ["Rates +300bps", 82]].map(([t, y]) => (
          <g key={t as string} transform={`translate(16 ${y})`}><rect width="104" height="22" rx="11" fill="#1d4466" /><text x="52" y="15" textAnchor="middle" fontSize="10" fill="#fff">{t}</text></g>
        ))}
        <g transform="translate(132 22)"><rect width="94" height="70" rx="10" fill="#1d4466" /><rect x="8" y="10" width="62" height="6" rx="3" fill={T} /><rect x="8" y="24" width="78" height="6" rx="3" fill="#3b6385" /><rect x="8" y="38" width="50" height="6" rx="3" fill="#3b6385" /><text x="8" y="60" fontSize="9" fill={A}>What if oil -20%?</text></g>
        <text x="120" y="130" textAnchor="middle" fontSize="10" fill="#9fb4c8">Rupee loss per scenario, in plain English</text>
      </>}
      {n === 5 && <>
        <path d="M70 100V70a30 30 0 1 1 60 0v30l9 12H61z" fill="#1d4466" stroke={T} strokeWidth="3" strokeLinejoin="round" />
        <circle cx="132" cy="44" r="9" fill={R} />
        <g transform="translate(150 70)"><rect width="76" height="50" rx="8" fill="#1d4466" /><path d="M6 8l32 22 32-22" fill="none" stroke={T} strokeWidth="2.5" /><text x="38" y="46" textAnchor="middle" fontSize="8.5" fill="#9fb4c8">limit breached</text></g>
        <text x="20" y="136" fontSize="10" fill="#9fb4c8">Email arrives the same night</text>
      </>}
    </svg>
  );
}

export function Logo({ className = "h-8 w-8" }: { className?: string }) { return <img src="/logo.svg" alt="" className={className} />; }
export { N };
