import { ReactNode } from "react";
import { ApiError } from "../lib/api";

export const Skeleton = ({ h = 16, w = "100%" }: { h?: number; w?: number | string }) => (
  <div className="skeleton" style={{ height: h, width: w }} />
);

export function Panel({ title, children, right, className = "" }: { title?: string; children: ReactNode; right?: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || right) && (
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">{title}</h2>
          {right}
        </div>
      )}
      {children}
    </section>
  );
}

export function ErrorBox({ error, retry }: { error: unknown; retry?: () => void }) {
  const msg = error instanceof ApiError ? error.message : String(error);
  return (
    <div className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-200">
      {msg}
      {retry && (
        <button className="ml-3 underline" onClick={retry}>
          Retry
        </button>
      )}
    </div>
  );
}

/** Wraps a react-query result: skeleton while loading, inline error with retry, then the content. */
export function Async<T>({ q, children, rows = 3 }: { q: { data?: T; isLoading: boolean; error: unknown; refetch: () => void }; children: (d: T) => ReactNode; rows?: number }) {
  if (q.isLoading)
    return (
      <div className="space-y-2">
        {Array.from({ length: rows }).map((_, i) => (
          <Skeleton key={i} h={18} w={`${90 - i * 12}%`} />
        ))}
      </div>
    );
  if (q.error) return <ErrorBox error={q.error} retry={q.refetch} />;
  return <>{children(q.data as T)}</>;
}

export const Kpi = ({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) => (
  <div className="card">
    <div className="label">{label}</div>
    <div className="mt-1 text-xl font-semibold tabular-nums">{value}</div>
    {sub && <div className="text-xs text-ink-soft dark:text-slate-400">{sub}</div>}
  </div>
);

const REGIME: Record<string, string> = {
  calm: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200",
  volatile: "bg-amber-100 text-amber-800 dark:bg-amber-900 dark:text-amber-200",
  stressed: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200",
};
export const RegimeBadge = ({ regime }: { regime?: string | null }) =>
  regime ? <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${REGIME[regime] ?? ""}`}>{regime}</span> : null;

export const Disclaimer = () => <p className="text-xs text-ink-soft dark:text-slate-400">Analytical output, not investment advice.</p>;
