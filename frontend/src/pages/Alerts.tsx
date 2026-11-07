import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Async, Badge, Button, EmptyState, ErrorBox, PageHeader, Panel, ScrollSlide, Table } from "../components/ui";
import { api, patch, put } from "../lib/api";

const METRICS = [
  { k: "var95_1d_pct", label: "1-day VaR95 above (% of value)", hint: "e.g. 3" },
  { k: "max_drawdown", label: "Drawdown worse than (fraction)", hint: "e.g. 0.15" },
  { k: "hhi", label: "Concentration (HHI) above", hint: "e.g. 0.30" },
  { k: "single_asset_weight", label: "Largest holding above (fraction)", hint: "e.g. 0.35" },
];

export default function Alerts() {
  const { id } = useParams();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["limits", id], queryFn: () => api(`/portfolios/${id}/limits`) });
  const me = useQuery({ queryKey: ["me"], queryFn: () => api("/me") });
  const [vals, setVals] = useState<Record<string, { threshold: string; active: boolean }>>({});
  useEffect(() => {
    if (q.data) setVals(Object.fromEntries(q.data.limits.map((l: any) => [l.metric, { threshold: String(l.threshold), active: l.active }])));
  }, [q.data]);
  const save = useMutation({
    mutationFn: () => put(`/portfolios/${id}/limits`, Object.entries(vals).filter(([, v]) => v.threshold !== "").map(([metric, v]) => ({ metric, threshold: Number(v.threshold), active: v.active }))),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["limits", id] }),
  });
  const [toast, setToast] = useState("");
  useEffect(() => { if (!toast) return; const t = setTimeout(() => setToast(""), 8000); return () => clearTimeout(t); }, [toast]);
  const optIn = useMutation({ mutationFn: (v: boolean) => patch("/me", { alert_opt_in: v }), onSuccess: () => qc.invalidateQueries({ queryKey: ["me"] }) });
  const resend = useMutation({
    mutationFn: () => patch("/me", { alert_opt_in: true }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["me"] }); setToast(`Confirmation email sent to ${me.data?.email} from no-reply@sns.amazonaws.com`); },
  });
  return (
    <div className="space-y-4">
      <PageHeader title="Risk limit alerts" right={<Link className="btn-ghost" to={`/portfolios/${id}`}>Dashboard</Link>} />
      {toast && <div role="status" className="rounded-lg border border-emerald-400/30 bg-emerald-400/10 p-3 text-sm text-up">{toast}</div>}
      <ScrollSlide from="left"><Panel title="Email alerts">
        <Async q={me}>{(m: any) => {
          const st = m.alert_subscription as string | undefined;
          const badge = !m.alert_opt_in || st === "none" ? <Badge>Not subscribed</Badge> : st === "confirmed" ? <Badge tone="up">Confirmed</Badge>
            : st === "unknown" ? <Badge>Status unavailable</Badge> : <Badge tone="warn">Waiting for you to click the link in your inbox (check spam)</Badge>;
          return (<div className="space-y-3">
            <label className="flex items-start gap-2 text-sm"><input id="opt-in" className="mt-0.5" type="checkbox" checked={m.alert_opt_in} onChange={(e) => optIn.mutate(e.target.checked)} />
              Email me at {m.email} when a limit is breached (AWS sends a one-time confirmation link first)</label>
            <div className="flex flex-wrap items-center gap-3 text-sm"><span className="text-ink-soft">Subscription for <b className="text-ink">{m.email}</b>:</span>{badge}
              {st !== "confirmed" && <Button variant="ghost" className="!py-1 text-xs" disabled={resend.isPending} onClick={() => resend.mutate()}>
                {resend.isPending ? "Sending..." : m.alert_opt_in ? "Resend confirmation" : "Send confirmation email"}</Button>}</div>
            {(resend.error || optIn.error) && <ErrorBox error={resend.error ?? optIn.error} />}
          </div>);
        }}</Async>
      </Panel></ScrollSlide>
      <ScrollSlide from="right"><Panel title="Limits" right={<Button onClick={() => save.mutate()} disabled={save.isPending}>Save limits</Button>}>
        <Async q={q}>{() => (
          <div className="space-y-3">{METRICS.map((m) => (
            <div key={m.k} className="flex flex-wrap items-center gap-3 text-sm">
              <label htmlFor={m.k} className="w-full sm:w-72">{m.label}</label>
              <input id={m.k} className="input !w-32" type="number" step="any" placeholder={m.hint} value={vals[m.k]?.threshold ?? ""} onChange={(e) => setVals({ ...vals, [m.k]: { threshold: e.target.value, active: vals[m.k]?.active ?? true } })} />
              <label className="flex items-center gap-1"><input type="checkbox" checked={vals[m.k]?.active ?? true} onChange={(e) => setVals({ ...vals, [m.k]: { threshold: vals[m.k]?.threshold ?? "", active: e.target.checked } })} />active</label>
            </div>))}</div>)}</Async>
        {save.error && <ErrorBox error={save.error} />}
      </Panel></ScrollSlide>
      <ScrollSlide from="left"><Panel title="Alert history">
        <Async q={q}>{(d: any) => d.events.length === 0 ? <EmptyState title="No alerts sent yet">The nightly check runs after each price update.</EmptyState> :
          <Table left><thead><tr><th>When</th><th>Metric</th><th>Value</th></tr></thead><tbody>{d.events.map((e: any, i: number) => <tr key={i}><td>{new Date(e.sent_at).toLocaleString()}</td><td>{e.metric}</td><td>{Number(e.value).toFixed(4)}</td></tr>)}</tbody></Table>}</Async>
      </Panel></ScrollSlide>
    </div>
  );
}
