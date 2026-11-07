import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { manager, signIn } from "../lib/auth";

export default function Callback() {
  const [err, setErr] = useState("");
  useEffect(() => {
    manager().signinRedirectCallback().then(() => { window.location.replace("/portfolios"); }).catch((e) => setErr(e instanceof Error ? e.message : String(e)));
  }, []);
  return (
    <div className="mx-auto max-w-sm py-20 text-center" role={err ? "alert" : "status"} aria-live="polite">
      {err ? (
        <div className="card space-y-3">
          <h1 className="text-lg font-semibold">We could not sign you in</h1>
          <p className="text-sm text-ink-soft dark:text-slate-300">Your sign-in session may have expired or been opened in another tab. Please try again.</p>
          <p className="break-words text-xs text-ink-soft dark:text-slate-400">{err}</p>
          <div className="flex justify-center gap-3">
            <button className="btn" onClick={signIn}>Try again</button>
            <Link to="/" className="btn-ghost">Back home</Link>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-slate-300 border-t-brand dark:border-slate-600 dark:border-t-brand-dark" aria-hidden="true" />
          <p className="text-sm">Signing you in...</p>
        </div>
      )}
    </div>
  );
}
