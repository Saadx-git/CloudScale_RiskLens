import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Async, Panel, RegimeBadge } from "../components/ui";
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
    <div className="space-y-4 py-4">
      <h1 className="text-xl font-semibold">Your portfolios</h1>
      <Panel>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (name.trim()) create.mutate(); }}>
          <input id="new-portfolio" className="input" placeholder="New portfolio name" value={name} onChange={(e) => setName(e.target.value)} />
          <button className="btn" disabled={create.isPending}>Create</button>
        </form>
      </Panel>
      <Async q={q}>
        {(rows: any[]) => rows.length === 0 ? <p className="text-sm">No portfolios yet. Create one above.</p> : (
          <div className="grid gap-3 md:grid-cols-2">
            {rows.map((p) => (
              <div key={p.id} className="card space-y-2">
                <div className="flex items-center justify-between"><Link to={`/portfolios/${p.id}`} className="font-semibold">{p.name}</Link><RegimeBadge regime={p.regime} /></div>
                <div className="text-sm">Value {pkr(p.market_value)} | VaR95 {pkr(p.var95_1d)} | {p.holdings_count} holdings</div>
                <div className="flex gap-2 text-sm">
                  <Link className="btn-ghost" to={`/portfolios/${p.id}/holdings`}>Holdings</Link>
                  <button className="btn-ghost" onClick={() => remove.mutate(p.id)}>Delete</button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Async>
    </div>
  );
}
