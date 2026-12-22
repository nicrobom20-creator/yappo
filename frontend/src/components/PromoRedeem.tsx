import { FormEvent, useState } from "react";
import { api } from "../api";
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
  const { setUser, notify } = useApp();
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<RedeemResult | null>(null);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api<RedeemResult>("/api/promo/redeem", {
        method: "POST",
        body: JSON.stringify({ code }),
      });
      setResult(data);
      if (data.user) setUser(data.user);
      notify(data.message);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не получилось активировать код");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" className={compact ? "nw-ghost" : "nw-go"} onClick={() => { setOpen(true); setResult(null); setError(""); }}>
        Ввести промокод
      </button>
      {open && (
        <div className="promo-mask" role="dialog" aria-modal="true" aria-label="Промокод">
          <form className="promo-sheet" onSubmit={(event) => void submit(event)}>
            <b>Промокод партнёра</b>
            <p className="fine">Один код на аккаунт. Награды приходят сразу: монеты, вещи, Premium или спутник.</p>
            <input
              className="field"
              value={code}
              onChange={(event) => setCode(event.target.value.toUpperCase())}
              placeholder="Например YAPPO-GO"
              autoCapitalize="characters"
              maxLength={16}
            />
            {error && <p className="fine" style={{ color: "#ff8a8a" }}>{error}</p>}
            {result && (
              <div className="promo-ok">
                <b>Готово</b>
                {(result.lines || []).map((line) => <div key={line}>{line}</div>)}
                {!result.lines?.length && <div>{result.message}</div>}
              </div>
            )}
            <div style={{ display: "flex", gap: 8 }}>
              <button type="button" className="nw-ghost" style={{ flex: 1 }} onClick={() => setOpen(false)}>Закрыть</button>
              <button type="submit" className="nw-go" style={{ flex: 1 }} disabled={busy || !code.trim()}>{busy ? "Проверяем…" : "Активировать"}</button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
