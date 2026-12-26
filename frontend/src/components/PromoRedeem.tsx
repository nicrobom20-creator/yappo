import { FormEvent, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ApiError, api } from "../api";
import { useApp } from "../state";
import type { User } from "../types";

type Reward = {
  coins?: number;
  wardrobe?: { id: string; name: string }[];
  premium_days?: number;
  mascot?: string;
  mascot_name?: string;
};

type RedeemResult = {
  message: string;
  lines?: string[];
  reward?: Reward;
  user?: User;
};

export function PromoRedeem({ compact = false }: { compact?: boolean }) {
  const { setUser } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const dialog = useRef<HTMLDialogElement>(null);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<RedeemResult | null>(null);
  const [error, setError] = useState("");

  function show() {
    setResult(null);
    setError("");
    dialog.current?.showModal();
  }

  useEffect(() => {
    if (location.hash === "#promo") show();
  }, [location.hash]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy || result || !code.trim()) return;
    setBusy(true);
    setError("");
    const control = new AbortController();
    const timer = window.setTimeout(() => control.abort(), 15000);
    try {
      const data = await api<RedeemResult>("/api/promo/redeem", {
        method: "POST", signal:control.signal,
        body: JSON.stringify({ code:code.trim() }),
      });
      setResult(data);
      setCode("");
      const next = data.user;
      if (next) setUser(current => current?.id === next.id ? next : current);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Не удалось получить подтверждение. Проверь награды в профиле.");
    } finally {
      clearTimeout(timer);
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" className={compact ? "nw-ghost" : "nw-go"} aria-haspopup="dialog" onClick={show}>
        Ввести промокод
      </button>
        <dialog ref={dialog} className="promo-entry" aria-label="Промокод"
          onCancel={event => { if (busy) event.preventDefault(); }}
          onClose={() => {
            if (location.hash === "#promo") navigate(location.pathname+location.search, {replace:true});
          }}>
          <form className="promo-sheet" onSubmit={(event) => void submit(event)}>
            <b>Промокод партнёра</b>
            {!result && <>
            <p className="fine">Можно активировать один код на аккаунт. Награда зависит от кода.</p>
            <input
              className="field"
              aria-label="Код партнёра"
              value={code}
              disabled={busy}
              onChange={(event) => setCode(event.target.value.toUpperCase())}
              placeholder="Например YAPPO-GO"
              autoComplete="off"
              autoCapitalize="characters"
              maxLength={16}
            />
            </>}
            {error && <p role="alert" className="fine" style={{ color: "#ffaaaa" }}>{error}</p>}
            {result && (
              <div className="promo-ok" role="status">
                <b>Готово</b>
                {(result.lines || []).map((line) => <div key={line}>{line}</div>)}
                {!result.lines?.length && <div>{result.message}</div>}
              </div>
            )}
            {!result && <button type="submit" className="nw-go" disabled={busy || !code.trim()}>{busy ? "Проверяем…" : "Активировать"}</button>}
            <button type="button" className="nw-ghost" disabled={busy} onClick={() => dialog.current?.close()}>Закрыть</button>
          </form>
        </dialog>
    </>
  );
}
