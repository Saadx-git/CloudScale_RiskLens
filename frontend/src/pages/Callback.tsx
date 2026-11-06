import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { manager } from "../lib/auth";

export default function Callback() {
  const nav = useNavigate();
  const [err, setErr] = useState("");
  useEffect(() => {
    manager().signinRedirectCallback().then(() => { window.location.replace("/portfolios"); }).catch((e) => setErr(String(e)));
  }, [nav]);
  return <p className="py-10 text-sm">{err || "Signing you in..."}</p>;
}
