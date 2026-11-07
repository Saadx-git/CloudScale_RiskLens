import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { manager } from "../lib/auth";
import { ErrorBox } from "./ui";

/** Modal confirmation for permanent account deletion; the user must type DELETE. */
export default function DeleteAccountDialog({ onClose }: { onClose: () => void }) {
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<unknown>(null);
  const nav = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    input.current?.focus();
    const esc = (e: KeyboardEvent) => e.key === "Escape" && !busy && onClose();
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [busy, onClose]);
  const go = async () => {
    setBusy(true); setErr(null);
    try {
      await api("/me", { method: "DELETE", body: JSON.stringify({ confirm: "DELETE" }) });
      await manager().removeUser(); // local session only: the Cognito account is already gone, so no hosted-UI logout redirect
      nav("/", { state: { toast: "Your account was deleted" }, replace: true });
      onClose();
    } catch (e) { setErr(e); setBusy(false); }
  };
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4" role="presentation">
      <div role="alertdialog" aria-modal="true" aria-labelledby="del-h" aria-describedby="del-d" className="w-full max-w-md rounded-2xl border border-red-400/40 bg-raised p-5 shadow-2xl">
        <h2 id="del-h" className="text-lg font-bold text-red-300">Delete your account?</h2>
        <div id="del-d" className="mt-2 space-y-2 text-sm text-ink-soft">
          <p>This permanently deletes your portfolios, holdings, uploaded files, reports, risk limits, alerts and your sign-in account. It cannot be undone.</p>
          <p>Market data is shared and stays.</p>
        </div>
        <label htmlFor="del-confirm" className="mt-4 block text-sm text-ink-soft">Type <b className="num text-ink">DELETE</b> to confirm</label>
        <input id="del-confirm" ref={input} className="input mt-1" autoComplete="off" value={typed} onChange={(e) => setTyped(e.target.value)} disabled={busy} />
        {err != null && <div className="mt-3"><ErrorBox error={err} /></div>}
        <div className="mt-4 flex justify-end gap-2">
          <button className="btn-ghost" onClick={onClose} disabled={busy}>Cancel</button>
          <button className="btn-danger !bg-red-500/15" disabled={typed !== "DELETE" || busy} onClick={go}>{busy ? "Deleting your data..." : "Delete my account"}</button>
        </div>
      </div>
    </div>
  );
}
