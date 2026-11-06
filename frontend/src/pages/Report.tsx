import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Histogram } from "../components/charts";
import { Disclaimer, ErrorBox, Panel } from "../components/ui";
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
    <div className="space-y-4 py-4">
      <div className="flex items-center justify-between"><h1 className="text-xl font-semibold">Monte Carlo and report</h1><Link className="btn-ghost" to={`/portfolios/${id}`}>Dashboard</Link></div>
      <Panel title="Monte Carlo: 1-month loss distribution (10,000 paths)" right={<button className="btn" disabled={mc.start.isPending || ["queued", "running"].includes(mc.q.data?.status)} onClick={() => mc.start.mutate()}>Run Monte Carlo</button>}>
        {!mc.q.data ? <p className="text-sm">Runs as a background job and usually finishes in a few seconds.</p> : mc.q.data.status === "failed" ? <ErrorBox error={mc.q.data.error} /> : mc.q.data.status !== "done" ? <p className="text-sm">Job {mc.q.data.status}...</p> : (
          <>
            <div className="mb-3 grid grid-cols-3 gap-3 text-sm"><div><div className="label">VaR 95%</div>Rs {Math.round(r.var95).toLocaleString()}</div><div><div className="label">VaR 99%</div>Rs {Math.round(r.var99).toLocaleString()}</div><div><div className="label">Expected shortfall</div>Rs {Math.round(r.es95).toLocaleString()}</div></div>
            <Histogram counts={r.histogram.counts} edges={r.histogram.edges} marks={[{ label: "VaR95", value: r.var95 }, { label: "VaR99", value: r.var99 }]} />
          </>)}
      </Panel>
      <Panel title="AI narrative" right={<button className="btn" onClick={() => narrative.mutate()} disabled={narrative.isPending}>{narrative.isPending ? "Model warming up..." : "Explain my risk"}</button>}>
        {narrative.data ? <pre className="whitespace-pre-wrap font-sans text-sm">{narrative.data.narrative}</pre> : <p className="text-sm">Uses the latest saved risk numbers only.</p>}
        {narrative.error && <ErrorBox error={narrative.error} />}
      </Panel>
      <Panel title="PDF report" right={<button className="btn" disabled={pdf.start.isPending || ["queued", "running"].includes(pdf.q.data?.status)} onClick={() => pdf.start.mutate()}>Generate PDF</button>}>
        {pdf.q.data ? <p className="text-sm">Report {pdf.q.data.status}. {pdf.q.data.status === "done" && <a className="underline" href={pdf.q.data.download_url}>Download PDF</a>}{pdf.q.data.status === "failed" && pdf.q.data.error}</p> : <p className="text-sm">Metrics, charts and the AI narrative in one document. You also get an email when it is ready.</p>}
      </Panel>
      <Disclaimer />
    </div>
  );
}
