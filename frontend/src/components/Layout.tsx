import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ReactNode, useEffect, useRef, useState } from "react";
import { Link, matchPath, NavLink, useLocation, useNavigate, useOutlet } from "react-router-dom";
import { api } from "../lib/api";
import { currentUser, isAdmin, signIn, signOut } from "../lib/auth";
import { Icon, ICONS, Logo } from "./landing/art";
import DeleteAccountDialog from "./DeleteAccount";
import Ticker from "./Ticker";

function staleDays(last: string) {
  let d = new Date(last + "T00:00:00"), n = 0;
  const today = new Date();
  while (d < today) {
    d.setDate(d.getDate() + 1);
    if (d.getDay() % 6 !== 0 && d < today) n++;
  }
  return n;
}

interface Item { key: string; label: string; icon: string; to: string; end?: boolean; admin?: boolean }

const ring = "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand";

function useStored(key: string, initial: boolean) {
  const [v, setV] = useState(() => { try { const s = localStorage.getItem(key); return s == null ? initial : s === "1"; } catch { return initial; } });
  const set = (n: boolean) => { setV(n); try { localStorage.setItem(key, n ? "1" : "0"); } catch { /* storage unavailable */ } };
  return [v, set] as const;
}

// pages that use the full screen width (the user is rolling this out page by page)
const WIDE = [/^\/portfolios\/[^/]+$/];

export default function Layout() {
  const { pathname } = useLocation();
  const outlet = useOutlet();
  const reduce = useReducedMotion();
  const nav = useNavigate();
  const [user, setUser] = useState<{ email?: string } | null>(null);
  const [admin, setAdmin] = useState(false);
  const [signedIn, setSignedIn] = useState(false);
  const [collapsed, setCollapsed] = useStored("rl-sidebar-collapsed", false);
  const [more, setMore] = useState(false);
  useEffect(() => {
    currentUser().then((u) => {
      setSignedIn(!!u);
      setAdmin(isAdmin(u));
      setUser(u ? { email: (u.profile as any)?.email } : null);
    });
  }, []);
  useEffect(() => setMore(false), [pathname]);
  const status = useQuery({ queryKey: ["data-status"], queryFn: () => api("/data-status"), enabled: signedIn });
  const portfolios = useQuery({ queryKey: ["portfolios"], queryFn: () => api("/portfolios"), enabled: signedIn });
  const last: string | null = status.data?.last_price_date ?? null;
  const stale = last ? staleDays(last) > 3 : false;

  const page = (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div key={pathname} initial={reduce ? false : { opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} exit={reduce ? { opacity: 0 } : { opacity: 0, y: -10 }} transition={{ duration: 0.28, ease: [0.16, 1, 0.3, 1] }}>
        {outlet}
      </motion.div>
    </AnimatePresence>
  );

  // Public pages: Landing draws its own nav; Callback gets a bare brand bar. No sidebar.
  if (pathname === "/") return page;
  if (pathname === "/callback")
    return (
      <div className="mx-auto min-h-screen max-w-6xl px-4">
        <header className="flex items-center py-4"><Link to="/" className={`flex items-center gap-2 text-lg font-bold text-brand ${ring}`}><Logo className="h-6 w-6" />RiskLens</Link></header>
        {page}
      </div>
    );

  const pid = matchPath("/portfolios/:id/*", pathname)?.params.id ?? portfolios.data?.[0]?.id;
  const base = pid ? `/portfolios/${pid}` : "/portfolios";
  const items: Item[] = [
    { key: "portfolios", label: "Portfolios", icon: "wallet", to: "/portfolios", end: true },
    { key: "dashboard", label: "Dashboard", icon: "gauge", to: base, end: true },
    { key: "holdings", label: "Holdings", icon: "list", to: pid ? `${base}/holdings` : "/portfolios" },
    { key: "stress", label: "Stress", icon: "bolt", to: pid ? `${base}/stress` : "/portfolios" },
    { key: "forecast", label: "Forecast", icon: "trend", to: pid ? `${base}/forecast` : "/portfolios" },
    { key: "backtest", label: "Backtest", icon: "back", to: "/backtest" },
    { key: "alerts", label: "Alerts", icon: "bell", to: pid ? `${base}/alerts` : "/portfolios" },
    { key: "report", label: "Report", icon: "doc", to: pid ? `${base}/report` : "/portfolios" },
    { key: "admin", label: "Admin", icon: "shield", to: "/admin", admin: true },
  ].filter((i) => !i.admin || admin);
  const main = items.slice(0, 5), rest = items.slice(5);
  const currentName = portfolios.data?.find((p: any) => p.id === pid)?.name;

  const link = (i: Item, compact: boolean) => (
    <NavLink key={i.key} to={i.to} end={i.end ?? false} aria-label={i.label} title={compact ? i.label : undefined}
      className={({ isActive }) => `group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${ring} ${isActive && (i.key !== "portfolios" || pathname === "/portfolios") ? "bg-brand/10 text-brand" : "text-ink-soft hover:bg-white/5 hover:text-ink"}`}>
      {({ isActive }) => (
        <>
          {isActive && <motion.span layoutId="side-active" className="absolute inset-y-1.5 left-0 w-0.5 rounded bg-brand shadow-[0_0_10px_#2fc0a6]" />}
          <Icon d={ICONS[i.icon]} className="h-5 w-5 shrink-0" />
          {!compact && <span className="truncate">{i.label}</span>}
        </>
      )}
    </NavLink>
  );

  return (
    <div className="flex min-h-screen">
      {/* desktop sidebar */}
      <motion.aside initial={false} animate={{ width: collapsed ? 68 : 224 }} transition={{ duration: reduce ? 0 : 0.25, ease: [0.16, 1, 0.3, 1] }}
        className="sticky top-0 hidden h-screen shrink-0 flex-col border-r border-line bg-surface/80 backdrop-blur md:flex" aria-label="Primary">
        <Link to="/" className={`flex h-14 items-center gap-2 px-5 text-lg font-bold text-brand ${ring}`}><Logo className="h-7 w-7 shrink-0" />{!collapsed && <span>RiskLens</span>}</Link>
        <nav className="flex-1 space-y-1 overflow-y-auto px-2 py-2" aria-label="App sections">{items.map((i) => link(i, collapsed))}</nav>
        <button onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed}
          className={`m-2 flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-ink-soft hover:bg-white/5 hover:text-ink ${ring}`}>
          <Icon d={ICONS.chevron} className={`h-5 w-5 shrink-0 transition-transform ${collapsed ? "" : "rotate-180"}`} />{!collapsed && <span>Collapse</span>}
        </button>
      </motion.aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-line bg-bg/85 backdrop-blur">
          <div className="flex h-14 items-center gap-3 px-4">
            <Link to="/" className={`flex items-center gap-2 font-bold text-brand md:hidden ${ring}`} aria-label="RiskLens home"><Logo className="h-7 w-7" /></Link>
            {signedIn && portfolios.data?.length > 0 ? (
              <select className="input !w-auto max-w-[55%] !py-1.5" aria-label="Portfolio" value={pid && portfolios.data.some((p: any) => p.id === pid) && matchPath("/portfolios/:id/*", pathname) ? pid : ""}
                onChange={(e) => e.target.value && nav(`/portfolios/${e.target.value}`)}>
                <option value="">Switch portfolio...</option>
                {portfolios.data.map((p: any) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            ) : currentName ? <span className="truncate text-sm font-medium">{currentName}</span> : null}
            {signedIn && last && (
              <span className={`num hidden rounded-full border px-2.5 py-1 text-xs sm:inline-block ${stale ? "border-amber-400/40 bg-amber-400/10 text-warn" : "border-line text-ink-soft"}`}>
                Prices as of {last}{stale ? " (older than 3 trading days)" : ""}
              </span>
            )}
            <div className="ml-auto"><AccountMenu signedIn={signedIn} email={user?.email} /></div>
          </div>
          {signedIn && last && stale && <p className="num border-t border-amber-400/30 bg-amber-400/10 px-4 py-1 text-xs text-warn sm:hidden">Prices as of {last} (older than 3 trading days)</p>}
          {signedIn && last && !stale && <p className="num px-4 pb-1 text-xs text-ink-soft sm:hidden">Prices as of {last}</p>}
          <div className="border-t border-line bg-surface/60"><Ticker /></div>
        </header>

        <main className={`mx-auto w-full flex-1 px-4 pb-28 pt-5 md:pb-10 ${WIDE.some((r) => r.test(pathname)) ? "max-w-[1600px] sm:px-8" : "max-w-6xl"}`}>
          {page}
          <footer className="mt-10 border-t border-line pt-4 text-xs text-ink-soft">Analytical output, not investment advice.</footer>
        </main>
      </div>

      {/* phone bottom tab bar */}
      <nav aria-label="Primary" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-6 border-t border-line bg-surface/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden">
        {main.map((i) => (
          <NavLink key={i.key} to={i.to} end={i.end ?? false} className={({ isActive }) => `flex flex-col items-center gap-0.5 py-2 text-[10px] font-medium ${ring} ${isActive && (i.key !== "portfolios" || pathname === "/portfolios") ? "text-brand" : "text-ink-soft"}`}>
            <Icon d={ICONS[i.icon]} className="h-5 w-5" />{i.label}
          </NavLink>
        ))}
        <button onClick={() => setMore(!more)} aria-expanded={more} aria-haspopup="dialog" className={`flex flex-col items-center gap-0.5 py-2 text-[10px] font-medium ${ring} ${more ? "text-brand" : "text-ink-soft"}`}>
          <Icon d={ICONS.more} className="h-5 w-5" />More
        </button>
      </nav>
      <AnimatePresence>
        {more && (
          <MoreSheet onClose={() => setMore(false)}>
            {rest.map((i) => <div key={i.key}>{link(i, false)}</div>)}
            <button onClick={signedIn ? signOut : signIn} className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-ink-soft hover:bg-white/5 ${ring}`}><Icon d={ICONS.logout} className="h-5 w-5" />{signedIn ? "Sign out" : "Sign in"}</button>
          </MoreSheet>
        )}
      </AnimatePresence>
    </div>
  );
}

function MoreSheet({ children, onClose }: { children: ReactNode; onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    ref.current?.querySelector<HTMLElement>("a,button")?.focus();
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <motion.div className="fixed inset-0 z-30 md:hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
      <div className="absolute inset-0 bg-black/60" onClick={onClose} aria-hidden="true" />
      <motion.div ref={ref} role="dialog" aria-label="More pages" initial={{ y: 40 }} animate={{ y: 0 }} exit={{ y: 40 }}
        className="absolute inset-x-3 bottom-20 space-y-1 rounded-2xl border border-line bg-raised p-2 shadow-2xl">{children}</motion.div>
    </motion.div>
  );
}

function AccountMenu({ signedIn, email }: { signedIn: boolean; email?: string }) {
  const [open, setOpen] = useState(false);
  const [del, setDel] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  if (!signedIn) return <button className="btn" onClick={signIn}>Sign in</button>;
  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(!open)} aria-label="Account menu" aria-haspopup="menu" aria-expanded={open}
        className={`flex h-9 w-9 items-center justify-center rounded-full border border-[#2a3c58] bg-raised text-brand hover:border-brand ${ring}`}>
        <Icon d={ICONS.user} className="h-5 w-5" />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div role="menu" initial={{ opacity: 0, y: -6, scale: 0.97 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -6 }}
            className="absolute right-0 mt-2 w-56 rounded-xl border border-line bg-raised p-1.5 shadow-2xl">
            {email && <p className="truncate px-3 py-2 text-xs text-ink-soft">{email}</p>}
            <button role="menuitem" autoFocus onClick={signOut} className={`flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-white/5 ${ring}`}><Icon d={ICONS.logout} className="h-4 w-4" />Sign out</button>
            <button role="menuitem" onClick={() => { setOpen(false); setDel(true); }} className={`flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-red-300 hover:bg-red-400/10 ${ring}`}>Delete account</button>
          </motion.div>
        )}
      </AnimatePresence>
      {del && <DeleteAccountDialog onClose={() => setDel(false)} />}
    </div>
  );
}
