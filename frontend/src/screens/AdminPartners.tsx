import { useEffect, useState } from "react";
import { api } from "../api";

type Snapshot = {
  summary: { active: number; pending: number; revenue: string; owed: string; held: string; payout_requests: number };
  rules: { share: string; hold_days: number; min_payout: string; stars_fee_rate: string; rollypay_fee_rate: string };
  partners: {
    id: number; channel: string; username: string; audience: number; status: string; frozen: boolean;
    fraud_note: string; signups: number; purchases: number; revenue: string; owed: string; held: string; method: string; mask: string;
  }[];
  payouts: { id: number; channel: string; amount: string; method: string; mask: string; status: string; created_at: string; paid_at: string }[];
};

function rub(value: string) {
  return `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Number(value || 0))} ₽`;
}

export function AdminPartners({ notify }: { notify: (message: string) => void }) {
  const [data, setData] = useState<Snapshot | null>(null);
  const [query, setQuery] = useState("");
  const [onlyPending, setOnlyPending] = useState(false);

  function load() {
    api<Snapshot>("/api/admin/partners").then(setData).catch((error: Error) => notify(error.message));
  }

  useEffect(() => { load(); }, []);

  async function act(path: string) {
    const next = await api<Snapshot>(path, { method: "POST" });
    setData(next);
  }

  if (!data) return <p>Собираем партнёров…</p>;
  const rows = data.partners.filter((row) => {
    const hay = `${row.channel} ${row.username}`.toLowerCase();
    if (query && !hay.includes(query.toLowerCase())) return false;
    if (onlyPending && row.status !== "pending") return false;
    return true;
  });
  const requests = data.payouts.filter((row) => row.status === "requested");
  return (
    <div className="mt-4 text-sm">
      <div className="grid grid-cols-2 gap-2">
        <Card label="Активных партнёров" value={String(data.summary.active)} hint={`${data.summary.pending} заявок на проверке`} />
        <Card label="Выручка по партнёрам" value={rub(data.summary.revenue)} />
        <Card label="К выплате сейчас" value={rub(data.summary.owed)} hint={`${data.summary.payout_requests} заявок`} />
        <Card label="На удержании" value={rub(data.summary.held)} />
      </div>
      <p className="mt-3 text-xs text-[#f3f6ee]/70">
        Доля {Math.round(Number(data.rules.share) * 100)}%. Удержание {data.rules.hold_days} дней. Минимум {rub(data.rules.min_payout)}.
        Комиссия Stars {Math.round(Number(data.rules.stars_fee_rate) * 100)}%, запасная комиссия RollyPay {Math.round(Number(data.rules.rollypay_fee_rate) * 100)}%, если в платеже нет своей.
      </p>
      <div className="mt-3 flex gap-2">
        <input className="admin-field flex-1" placeholder="Поиск по названию" value={query} onChange={(event) => setQuery(event.target.value)} />
        <button type="button" className="admin-btn h-12 px-3" onClick={() => setOnlyPending((value) => !value)}>{onlyPending ? "Все" : "Заявки"}</button>
      </div>
      <div className="mt-3 grid gap-2">
        {rows.map((row) => (
          <article key={row.id} className="admin-card p-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <b>{row.channel}</b>
                <div className="text-xs text-[#f3f6ee]/70">@{row.username || "без username"} · {row.audience.toLocaleString("ru-RU")} подп.</div>
              </div>
              <span>{statusLabel(row)}</span>
            </div>
            <p className="mt-1 text-xs">Регистрации {row.signups} · покупки {row.purchases} · выручка {rub(row.revenue)} · к выплате {rub(row.owed)}</p>
            {row.fraud_note && <p className="text-xs text-amber-200">{row.fraud_note}</p>}
            {row.status === "pending" && (
              <div className="mt-2 flex gap-2">
                <button type="button" className="admin-btn h-10 flex-1" onClick={() => void act(`/api/admin/partners/${row.id}/approve`).catch((error: Error) => notify(error.message))}>Одобрить</button>
                <button type="button" className="admin-choice h-10 flex-1" onClick={() => void act(`/api/admin/partners/${row.id}/reject`).catch((error: Error) => notify(error.message))}>Отклонить</button>
              </div>
            )}
          </article>
        ))}
      </div>
      <h2 className="mt-5 font-display text-2xl">Заявки на выплату</h2>
      <div className="mt-2 grid gap-2">
        {requests.map((row) => (
          <article key={row.id} className="admin-card p-3">
            <b>{row.channel}</b>
            <p>{rub(row.amount)} · {row.mask || row.method}</p>
            <div className="mt-2 flex gap-2">
              <button type="button" className="admin-btn h-10 flex-1" onClick={() => void act(`/api/admin/partner-payouts/${row.id}/approve`).catch((error: Error) => notify(error.message))}>Одобрить</button>
              <button type="button" className="admin-btn h-10 flex-1" onClick={() => void act(`/api/admin/partner-payouts/${row.id}/paid`).catch((error: Error) => notify(error.message))}>Выплачено</button>
              <button type="button" className="admin-choice h-10 flex-1" onClick={() => void act(`/api/admin/partner-payouts/${row.id}/reject`).catch((error: Error) => notify(error.message))}>Отклонить</button>
            </div>
          </article>
        ))}
        {!requests.length && <p className="text-xs text-[#f3f6ee]/60">Открытых заявок нет.</p>}
      </div>
    </div>
  );
}

function Card({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <article className="admin-card p-3">
      <div className="text-xs text-[#f3f6ee]/60">{label}</div>
      <div className="font-display text-xl">{value}</div>
      {hint && <div className="text-xs text-[#f3f6ee]/50">{hint}</div>}
    </article>
  );
}

function statusLabel(row: { status: string; frozen: boolean }) {
  if (row.frozen) return "На проверке";
  if (row.status === "active") return "Активен";
  if (row.status === "pending") return "Заявка";
  if (row.status === "rejected") return "Отклонена";
  return row.status;
}
