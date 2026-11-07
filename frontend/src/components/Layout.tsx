import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { currentUser, isAdmin, signIn, signOut } from "../lib/auth";

function staleDays(last: string) {
  let d = new Date(last + "T00:00:00"), n = 0;
  const today = new Date();
  while (d < today) {
    d.setDate(d.getDate() + 1);
    if (d.getDay() % 6 !== 0 && d < today) n++;
  }
  return n;
}

export default function Layout() {
  const [admin, setAdmin] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const nav = useNavigate();
  useEffect(() => {
    currentUser().then((u) => {
      setSignedIn(!!u);
      setAdmin(isAdmin(u));
    });
  }, []);
  const status = useQuery({ queryKey: ["data-status"], queryFn: () => api("/data-status"), enabled: signedIn });
  const portfolios = useQuery({ queryKey: ["portfolios"], queryFn: () => api("/portfolios"), enabled: signedIn });
  const last: string | null = status.data?.last_price_date ?? null;
  const stale = last ? staleDays(last) > 3 : false;
  return (
    <div className="mx-auto flex min-h-screen max-w-6xl flex-col px-4">
      <header className="flex flex-wrap items-center gap-3 py-3">
        <Link to="/" className="flex items-center gap-2 text-lg font-bold text-brand dark:text-brand-dark"><img src="/logo.svg" alt="" className="h-6 w-6" />RiskLens</Link>
        {signedIn && (
          <nav className="flex gap-3 text-sm">
            <NavLink to="/portfolios">Portfolios</NavLink>
            <NavLink to="/backtest">Backtest</NavLink>
            {admin && <NavLink to="/admin">Admin</NavLink>}
          </nav>
        )}
        <div className="ml-auto flex items-center gap-3 text-sm">
          {signedIn && portfolios.data?.length > 0 && (
            <select className="input !w-auto" aria-label="Portfolio" defaultValue="" onChange={(e) => e.target.value && nav(`/portfolios/${e.target.value}`)}>
              <option value="">Switch portfolio...</option>
              {portfolios.data.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          )}
          {signedIn ? <button className="btn-ghost" onClick={signOut}>Sign out</button> : <button className="btn" onClick={signIn}>Sign in</button>}
        </div>
      </header>
      {signedIn && last && (
        <div className={`mb-3 rounded-lg px-3 py-1.5 text-xs ${stale ? "bg-amber-100 text-amber-900 dark:bg-amber-900 dark:text-amber-100" : "bg-slate-100 text-ink-soft dark:bg-slate-800 dark:text-slate-300"}`}>
          Prices as of {last}{stale ? " (older than 3 trading days)" : ""}
        </div>
      )}
      <main className="flex-1 pb-10"><Outlet /></main>
      <footer className="border-t py-4 text-xs text-ink-soft dark:text-slate-400" style={{ borderColor: "var(--line)" }}>
        Analytical output, not investment advice.
      </footer>
    </div>
  );
}
