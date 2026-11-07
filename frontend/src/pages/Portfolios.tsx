import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Async, Button, EmptyState, PageHeader, Panel, RegimeBadge, ScrollSlide } from "../components/ui";
import { api, del, post } from "../lib/api";
import { pkr } from "../lib/format";

export default function Portfolios() {
  const qc = useQueryClient();
  const nav = useNavigate();
  const [name, setName] = useState("");
  const q = useQuery({ queryKey: ["portfolios"], queryFn: () => api("/portfolios") });
  const create = useMutation({
    mutationFn: () => post("/portfolios", { name }),
    onSuccess: (p: any) => { qc.invalidateQueries({ queryKey: ["portfolios"] }); nav(`/portfolios/${p.id}/holdings`); },
  });
  const remove = useMutation({ mutationFn: (id: string) => del(`/portfolios/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ["portfolios"] }) });
  return (
    <div className="space-y-4">
      <PageHeader title="Your portfolios" sub="Pick one to see its risk, or start a new one." />
      <ScrollSlide from="left"><Panel>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (name.trim()) create.mutate(); }}>
          <input id="new-portfolio" className="input" placeholder="New portfolio name" value={name} onChange={(e) => setName(e.target.value)} />
          <Button disabled={create.isPending}>Create</Button>
        </form>
      </Panel></ScrollSlide>
      <Async q={q}>
        {(rows: any[]) => rows.length === 0 ? <EmptyState title="No portfolios yet">Name one above and add your holdings to see your risk.</EmptyState> : (
          <div className="grid gap-3 md:grid-cols-2">
            {rows.map((p, i) => (
              <ScrollSlide key={p.id} from={i % 2 ? "right" : "left"}><Panel className="space-y-3">
                <div className="flex items-center justify-between"><Link to={`/portfolios/${p.id}`} className="truncate text-lg font-semibold text-ink hover:text-brand">{p.name}</Link><RegimeBadge regime={p.regime} /></div>
                <dl className="grid grid-cols-3 gap-2 text-sm"><div><dt className="label">Value</dt><dd className="num">{pkr(p.market_value)}</dd></div><div><dt className="label">VaR95</dt><dd className="num text-warn">{pkr(p.var95_1d)}</dd></div><div><dt className="label">Holdings</dt><dd className="num">{p.holdings_count}</dd></div></dl>
                <div className="flex gap-2 text-sm">
                  <Link className="btn-ghost" to={`/portfolios/${p.id}/holdings`}>Holdings</Link>
                  <Button variant="danger" aria-label={`Delete ${p.name}`} onClick={() => remove.mutate(p.id)}>Delete</Button>
                </div>
              </Panel></ScrollSlide>
            ))}
          </div>
        )}
      </Async>
    </div>
  );
}
