import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Histogram } from "../components/charts";
import { Button, Disclaimer, ErrorBox, PageHeader, Panel, ScrollSlide, StatTile } from "../components/ui";
import { api, post } from "../lib/api";

function useJob(kind: string, id?: string) {
  const [job, setJob] = useState<string | null>(null);
  const start = useMutation({ mutationFn: async () => setJob((await post(`/portfolios/${id}/jobs`, { type: kind })).job_id) });
  const q = useQuery({ queryKey: ["job", job], enabled: !!job, queryFn: () => api(`/jobs/${job}`), refetchInterval: (s) => (["done", "failed"].includes(s.state.data?.status) ? false : 2000) });
  return { start, q };
}

export default function Report() {
  const { id } = useParams();
  const mc = useJob("montecarlo", id);
  const pdf = useJob("report", id);
  const narrative = useMutation({ mutationFn: () => post(`/portfolios/${id}/narrative`) });
  const r = mc.q.data?.result;
  return (
    <div className="space-y-4">
      <PageHeader title="Monte Carlo and report" right={<Link className="btn-ghost" to={`/portfolios/${id}`}>Dashboard</Link>} />
      <ScrollSlide from="left">
      <Panel title="Monte Carlo: 1-month loss distribution (10,000 paths)" right={<Button disabled={mc.start.isPending || ["queued", "running"].includes(mc.q.data?.status)} onClick={() => mc.start.mutate()}>Run Monte Carlo</Button>}>
        {!mc.q.data ? <p className="text-sm text-ink-soft">Runs as a background job and usually finishes in a few seconds.</p> : mc.q.data.status === "failed" ? <ErrorBox error={mc.q.data.error} /> : mc.q.data.status !== "done" ? <p className="text-sm text-ink-soft" role="status">Job {mc.q.data.status}...</p> : (
          <>
            <div className="mb-3 grid grid-cols-1 gap-3 sm:grid-cols-3"><StatTile label="VaR 95%" value={r.var95} format={(n) => "Rs " + Math.round(n).toLocaleString()} tone="warn" /><StatTile label="VaR 99%" value={r.var99} format={(n) => "Rs " + Math.round(n).toLocaleString()} tone="warn" /><StatTile label="Expected shortfall" value={r.es95} format={(n) => "Rs " + Math.round(n).toLocaleString()} tone="down" /></div>
            <Histogram counts={r.histogram.counts} edges={r.histogram.edges} marks={[{ label: "VaR95", value: r.var95 }, { label: "VaR99", value: r.var99 }]} />
          </>)}
      </Panel>
      </ScrollSlide>
      <ScrollSlide from="right">
      <Panel title="AI narrative" right={<Button onClick={() => narrative.mutate()} disabled={narrative.isPending}>{narrative.isPending ? "Model warming up..." : "Explain my risk"}</Button>}>
        {narrative.data ? <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-ink">{narrative.data.narrative}</pre> : <p className="text-sm text-ink-soft">Uses the latest saved risk numbers only.</p>}
        {narrative.error && <ErrorBox error={narrative.error} />}
      </Panel>
      </ScrollSlide>
      <ScrollSlide from="left">
      <Panel title="PDF report" right={<Button disabled={pdf.start.isPending || ["queued", "running"].includes(pdf.q.data?.status)} onClick={() => pdf.start.mutate()}>Generate PDF</Button>}>
        {pdf.q.data ? <p className="text-sm" role="status">Report {pdf.q.data.status}. {pdf.q.data.status === "done" && <a className="font-medium text-brand underline" href={pdf.q.data.download_url}>Download PDF</a>}{pdf.q.data.status === "failed" && pdf.q.data.error}</p> : <p className="text-sm text-ink-soft">Metrics, charts and the AI narrative in one document. You also get an email when it is ready.</p>}
      </Panel>
      </ScrollSlide>
      <Disclaimer />
    </div>
  );
}
