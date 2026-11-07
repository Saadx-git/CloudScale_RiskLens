import { useQuery } from "@tanstack/react-query";
import { config } from "../lib/config";
import { Skeleton } from "./ui";

/** Public market snapshot (KSE-100 + top movers); shared by the Landing card and the ticker tape. */
export const useMarket = () =>
  useQuery({
    queryKey: ["market"],
    queryFn: async () => {
      const r = await fetch(config().marketApiUrl);
      if (!r.ok) throw new Error("Market data is not available right now");
      return r.json();
    },
  });

const Chg = ({ v }: { v: number }) => (
  <span className={`num ${v >= 0 ? "text-up" : "text-down"}`}>
    <span aria-hidden="true">{v >= 0 ? "▲" : "▼"} </span>{v >= 0 ? "+" : ""}{v}%
  </span>
);

export default function Ticker() {
  const m = useMarket();
  if (m.isLoading) return <div className="px-4 py-2"><Skeleton h={12} w="40%" /></div>;
  if (m.error || !m.data?.as_of) return <div className="px-4 py-1.5 text-xs text-ink-soft">Market data unavailable right now.</div>;
  const d = m.data;
  const items: { k: string; t: string; v?: number; lead?: string }[] = [];
  if (d.kse100) items.push({ k: "kse", t: "KSE-100", lead: Math.round(d.kse100.close).toLocaleString(), v: d.kse100.change_pct });
  for (const x of d.top_movers?.up ?? []) items.push({ k: "u" + x.ticker, t: x.ticker, v: x.change_pct });
  for (const x of d.top_movers?.down ?? []) items.push({ k: "d" + x.ticker, t: x.ticker, v: x.change_pct });
  const row = (hidden: boolean) => (
    <ul className="flex shrink-0 items-center gap-7 pr-7" aria-hidden={hidden || undefined}>
      {items.map((i) => (
        <li key={i.k} className="flex items-center gap-2 whitespace-nowrap text-xs">
          <span className="font-semibold text-ink">{i.t}</span>
          {i.lead && <span className="num text-ink-soft">{i.lead}</span>}
          {i.v != null && <Chg v={i.v} />}
        </li>
      ))}
      <li className="whitespace-nowrap text-xs text-ink-soft">as of {d.as_of}</li>
    </ul>
  );
  return (
    <div className="ticker-wrap relative overflow-hidden py-1.5" role="region" aria-label="Market ticker: KSE-100 and top movers">
      <div className="ticker-track animate-ticker hover:[animation-play-state:paused]">{row(false)}{row(true)}</div>
    </div>
  );
}
