import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { manager, signIn } from "../lib/auth";
import { Button } from "../components/ui";

export default function Callback() {
  const [err, setErr] = useState("");
  useEffect(() => {
    manager().signinRedirectCallback().then(() => { window.location.replace("/portfolios"); }).catch((e) => setErr(e instanceof Error ? e.message : String(e)));
  }, []);
  return (
    <div className="mx-auto max-w-sm py-20 text-center" role={err ? "alert" : "status"} aria-live="polite">
      {err ? (
        <div className="card space-y-3 text-center shadow-[0_0_40px_-10px_rgba(248,113,113,.4)]">
          <h1 className="text-lg font-semibold">We could not sign you in</h1>
          <p className="text-sm text-ink-soft">Your sign-in session may have expired or been opened in another tab. Please try again.</p>
          <p className="break-words text-xs text-ink-soft">{err}</p>
          <div className="flex justify-center gap-3">
            <Button onClick={signIn}>Try again</Button>
            <Link to="/" className="btn-ghost">Back home</Link>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          <motion.div className="mx-auto h-12 w-12 rounded-full border-4 border-line border-t-brand shadow-[0_0_24px_rgba(47,192,166,.35)]" animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 0.9, ease: "linear" }} aria-hidden="true" />
          <p className="text-sm text-ink-soft">Signing you in...</p>
        </div>
      )}
    </div>
  );
}
