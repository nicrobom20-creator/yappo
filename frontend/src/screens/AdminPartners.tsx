import { useEffect, useRef, useState } from "react";
import { stamp, useRead } from "./admin/shared";
import { api, readInitData } from "../api";

type Snapshot = {
  summary: { active: number; pending: number; revenue: string; owed: string; held: string; payout_requests: number };
  rules: { share: string; hold_days: number; min_payout: string; stars_fee_rate: string; rollypay_fee_rate: string };
  partners: {
    email: string; email_verified: boolean; email_verification_required?: boolean; password_set?: boolean;
    channel_url: string; application_number: number; promotion: string;
    applicant: string; contact_telegram_id?: number | null; public_id: string; telegram_id: number | null; submitted_at: string;
    id: number; channel: string; username: string; audience: number; audience_tier?: string; tier?: string; status: string; frozen: boolean;
    fraud_note: string; payout_review_id: string; signups: number; purchases: number; revenue: string; owed: string; held: string; method: string; mask: string;
  }[];
  payouts: { id: number; channel: string; amount: string; method: string; mask: string; status: string; blocked?: string; created_at: string; paid_at: string }[];
};

type PromoRow = {
  id: number; code: string; channel: string; partner_id: number; tier: string; active: boolean; uses: number;
  max_uses: number | null; expires_at: string | null;
  reward: { coins: number; wardrobe: string[]; premium_days: number; mascot: string };
};

function rub(value: string) {
  return `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(Number(value || 0))} ₽`;
}

type PayoutAction = "approve" | "reject" | "paid";
const tierNames: Record<string, string> = {
  micro: "До 10 тыс.", medium: "10–50 тыс.", large: "50–200 тыс.", top: "От 200 тыс.",
};
const confirmText = { approve: "Одобрить заявку", reject: "Отклонить заявку", paid: "Подтвердить выплату" };
const payoutLabels: Record<string, string> = {
  requested: "На рассмотрении", approved: "Одобрена", paid: "Выплачено", rejected: "Отклонена",
};

function Recipient({ row, notify }: {row: Snapshot["payouts"][number]; notify: (message: string) => void}) {
  const [value, setValue] = useState("");
  const [loading, setLoading] = useState(false);
  const current = useRef<AbortController>();
  useEffect(() => {
    function hide() {
      current.current?.abort();
      setLoading(false);
      setValue("");
    }
    document.addEventListener("visibilitychange", hide);
    window.addEventListener("pagehide", hide);
    const timer = value ? window.setTimeout(hide, 30000) : undefined;
    return () => {
      current.current?.abort();
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", hide);
      window.removeEventListener("pagehide", hide);
    };
  }, [value]);

  async function reveal() {
    if (value) return setValue("");
    if (loading) return;
    const controller = new AbortController();
    current.current = controller;
    setLoading(true);
    try {
      const data = await api<Pick<typeof row, "id" | "method" | "amount"> & { requisites: string }>(
        "/api/admin/partner-payouts/" + row.id + "/destination", {
          method: "POST", cache: "no-store", signal: controller.signal,
          body: JSON.stringify({ init_data: readInitData() }),
        }, false);
      if (controller.signal.aborted || document.hidden) return;
      if (data.id !== row.id || data.amount !== row.amount || data.method !== row.method || !data.requisites) {
        notify("Заявка изменилась. Обновите список перед переводом.");
        return;
      }
      setValue(data.requisites);
    } catch (error) {
      if (!controller.signal.aborted) notify((error as Error).message);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  return <div className="mt-2">
    {value && <bdi className="block select-text break-all font-mono">{value}</bdi>}
    <button type="button" className="adm-link" aria-expanded={!!value} disabled={loading} onClick={reveal}>
      {value ? "Скрыть реквизиты" : loading ? "Проверяем доступ…" : "Показать реквизиты на 30 секунд"}
    </button>
  </div>;
}

export function AdminPartners({ notify }: { notify: (message: string) => void }) {
  const snapshot = useRead<Snapshot>("/api/admin/partners");
  const promo = useRead<{ items: PromoRow[] }>("/api/admin/promo-codes");
  const [updated, setData] = useState<Snapshot>();
  const [saved, setCodes] = useState<PromoRow[]>();
  const [query, setQuery] = useState("");
  const [onlyPending, setOnlyPending] = useState(false);
  const [pending, confirm] = useState<{ id: number; action: PayoutAction }>();
  const [busy, lock] = useState(false);
  const data = updated ?? snapshot.data;
  const codes = saved ?? promo.data?.items;

  async function act(path: string, change?: string | { review_id: string }) {
    if (busy) return;
    lock(true);
    try {
      const request: RequestInit = { method: "POST" };
      if (typeof change === "string") {
        request.method = "PATCH";
        request.body = JSON.stringify({ tier: change });
      } else if (change) {
        request.body = JSON.stringify({ ...change, reviewed: true, init_data: readInitData() });
      }
      const next = await api<Snapshot>(path, request);
      setData(next);
      if (typeof change === "object") notify("Проверка завершена. Приостановка снята.");
      if (pending) notify("Статус заявки №" + pending.id + " обновлён");
    } catch (error) {
      notify((error as Error).message);
      // A reply may be lost after a successful operation. Refresh before retry.
      setData(undefined);
      snapshot.refresh();
    } finally {
      lock(false);
      confirm(undefined);
    }
  }

  if (!data) return snapshot.state;
  const rows = data.partners.filter((row) => {
    const hay = `${row.channel} @${row.username} ${row.email} ${row.public_id} ${row.channel_url}`.toLowerCase();
    if (query && !hay.includes(query.toLowerCase())) return false;
    if (onlyPending && row.status !== "pending") return false;
    return true;
  });
  const requests = data.payouts.filter(row => row.status === "requested" || row.status === "approved");
  const history = data.payouts.filter(row => row.status === "paid" || row.status === "rejected");
  return (
    <div className="mt-4 text-sm">
      <div className="grid grid-cols-2 gap-2">
        <Card label="Активных партнёров" value={String(data.summary.active)} hint={`На проверке · ${data.summary.pending}`} />
        <Card label="Выручка по партнёрам" value={rub(data.summary.revenue)} />
        <Card label="К выплате сейчас" value={rub(data.summary.owed)} hint={`В работе · ${data.summary.payout_requests}`} />
        <Card label="На удержании" value={rub(data.summary.held)} />
      </div>
      <p className="mt-3 text-xs text-[#f3f6ee]/70">
        Доля {Math.round(Number(data.rules.share) * 100)}%. Удержание {data.rules.hold_days} дней. Минимум {rub(data.rules.min_payout)}.
        Комиссия Stars {Math.round(Number(data.rules.stars_fee_rate) * 100)}%, запасная комиссия RollyPay {Math.round(Number(data.rules.rollypay_fee_rate) * 100)}%, если в платеже нет своей.
      </p>
      <h2 className="mt-5">Заявки на выплату</h2>
      <div className="grid gap-2">
        {requests.map(row => (
          <article key={row.id} className="admin-card p-3">
            <div className="adm-spread">
              <strong><bdi>{row.channel || "Без названия"}</bdi></strong>
              <b className="whitespace-nowrap">{rub(row.amount)}</b>
            </div>
            <small>№{row.id} · {payoutLabels[row.status]} · {stamp(row.created_at)} UTC</small>
            <p className="mt-2">{row.mask || "Реквизиты не указаны"}</p>
            {row.blocked && <p className="mt-2 text-amber-200">{row.blocked}</p>}
            {row.status === "approved" && !row.blocked && row.mask && !pending && !busy &&
              <Recipient row={row} notify={notify} />}
            {pending?.id === row.id ? (
              <div role="group" aria-label="Подтверждение заявки" className="mt-3 border-t border-white/10 pt-3">
                <strong>{confirmText[pending.action]} на {rub(row.amount)}?</strong>
                <p className="adm-muted">{pending.action === "paid"
                  ? "Проверьте реквизиты. Ставьте отметку только после фактического перевода. Кнопка меняет статус в журнале."
                  : "Проверьте получателя и сумму перед подтверждением."}</p>
                <div className="flex flex-wrap gap-2">
                  <button type="button" className="admin-choice" disabled={busy} onClick={() => confirm(undefined)}>Отмена</button>
                  <button type="button" className="admin-btn flex-1 p-2" disabled={busy}
                    onClick={() => void act(`/api/admin/partner-payouts/${row.id}/${pending.action}`)}>
                    {busy ? "Сохраняем…" : confirmText[pending.action]}
                  </button>
                </div>
              </div>
            ) : (
              <fieldset disabled={busy || !!pending} className="mt-2 flex flex-wrap gap-2 disabled:opacity-50">
                {row.status === "requested" && <button type="button" className="admin-btn flex-1 p-2" disabled={!!row.blocked || !row.mask}
                  onClick={() => confirm({id: row.id, action: "approve"})}>Одобрить</button>}
                <button type="button" className="admin-choice flex-1"
                  onClick={() => confirm({id: row.id, action: "reject"})}>Отклонить</button>
                {row.status === "approved" && <button type="button" className="adm-link w-full" disabled={!!row.blocked || !row.mask}
                  onClick={() => confirm({id: row.id, action: "paid"})}>Отметить как выплаченную</button>}
              </fieldset>
            )}
          </article>
        ))}
        {!requests.length && <p className="adm-muted">Открытых заявок нет.</p>}
      </div>
      {history.length > 0 && <details className="mt-3">
        <summary>Последние закрытые заявки · {history.length}</summary>
        <div className="adm-list mt-2">
          {history.map(row => <article key={row.id} className="adm-entry">
            <div className="adm-spread"><bdi>{row.channel}</bdi><b>{rub(row.amount)}</b></div>
            <small>№{row.id} · {payoutLabels[row.status]}{row.paid_at && " · " + row.paid_at.split("-").reverse().join(".")}</small>
          </article>)}
        </div>
      </details>}
      <h2 className="mt-5">Каналы</h2>
      <div className="mt-3 flex gap-2">
        <input className="admin-field flex-1" aria-label="Канал или @ник" placeholder="Канал, @ник или почта" value={query} onChange={(event) => setQuery(event.target.value)} />
        <button type="button" className="admin-btn h-12 px-3" onClick={() => setOnlyPending((value) => !value)}>{onlyPending ? "Все" : "Заявки"}</button>
      </div>
      <div className="mt-3 grid gap-2">
        {!rows.length && <p className="adm-muted">Нет подходящих каналов.</p>}
        {rows.map((row) => (
          <article key={row.id} className="admin-card p-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <b><bdi>{row.channel}</bdi></b>
                <div className="text-xs text-[#f3f6ee]/70">{row.username ? "@" + row.username : "Без @ника"} · {row.audience.toLocaleString("ru-RU")} подп.</div>
              </div>
              <span className="shrink-0">{statusLabel(row)}</span>
            </div>
            <details className="adm-application" open={row.status === "pending"}>
              <summary>Заявка №{row.id}{row.application_number > 1 ? " · повторная" : ""}</summary>
              <p>{stamp(row.submitted_at)} UTC</p>
              {row.channel_url && /^https:\/\/t\.me\/[a-z0-9_]+$/i.test(row.channel_url) &&
                <a className="adm-link" href={row.channel_url} target="_blank" rel="noopener noreferrer">{row.channel_url}</a>}
              <strong>Заявитель</strong>
              <p>{row.telegram_id ? <><bdi>{row.applicant}</bdi> · ID {row.telegram_id}</> : "Через сайт"}</p>
              {row.contact_telegram_id && <p>Телефон подтверждён · Telegram ID контакта {row.contact_telegram_id}</p>}
              <p>{row.public_id}</p>
              {row.email && <><p><bdi>{row.email}</bdi></p><p>{row.email_verified ? "Почта подтверждена" : row.email_verification_required ? "Ждём код из письма. После проверки можно одобрить заявку." : "Почта не подтверждена"}</p></>}
              {typeof row.password_set === "boolean" && <p>{row.password_set ? "Пароль задан" : "Пароль не задан"}</p>}
              <strong>Как планирует продвигать Yappo</strong>
              <p><bdi>{row.promotion || "Не указано"}</bdi></p>
            </details>
            <p className="mt-1 text-xs">Регистрации {row.signups} · покупки {row.purchases} · выручка {rub(row.revenue)} · к выплате {rub(row.owed)}</p>
            {row.fraud_note && <p className="text-xs text-amber-200">{row.fraud_note}</p>}
            {row.frozen && row.status === "active" && <details key={row.payout_review_id} className="mt-2">
              <summary>Проверить приостановку выплат</summary>
              <p className="adm-muted">Проверьте источник регистраций, покупки и возвраты. Снятие паузы сохранится в журнале. Деньги останутся на балансе.</p>
              <button type="button" className="admin-choice w-full p-2" disabled={busy || !!pending}
                onClick={() => void act(`/api/admin/partners/${row.id}/resume-payouts`, { review_id: row.payout_review_id })}>
                Проверил, снять паузу
              </button>
            </details>}
            <label className="mt-2 block text-xs text-[#f3f6ee]/70">Уровень охвата
              <select
                className="admin-field mt-1 w-full"
                value={row.tier || row.audience_tier || "micro"}
                disabled={busy || !!pending}
                onChange={event => void act(`/api/admin/partners/${row.id}/tier`, event.target.value)}
              >
                {Object.entries(tierNames).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
              </select>
            </label>
            {row.status === "pending" && (
              <div className="mt-2 flex gap-2">
                <button type="button" className="admin-btn h-10 flex-1" disabled={busy || !!pending || row.email_verification_required} onClick={() => void act(`/api/admin/partners/${row.id}/approve?version=${row.application_number || 0}`)}>Одобрить</button>
                <button type="button" className="admin-choice h-10 flex-1" disabled={busy || !!pending} onClick={() => void act(`/api/admin/partners/${row.id}/reject?version=${row.application_number || 0}`)}>Отклонить</button>
              </div>
            )}
          </article>
        ))}
      </div>
      <h2 className="mt-5 font-display text-2xl">Промокоды партнёров</h2>
      <div className="mt-2 grid gap-2">
        {promo.state}
        {codes?.map((row) => (
          <PromoAdmin key={row.id} row={row} notify={notify} onSaved={(items) => setCodes(items)} />
        ))}
        {codes?.length === 0 && <p className="text-xs text-[#f3f6ee]/60">Кодов пока нет.</p>}
      </div>
    </div>
  );
}

function PromoAdmin({ row, notify, onSaved }: { row: PromoRow; notify: (message: string) => void; onSaved: (items: PromoRow[]) => void }) {
  const [coins, setCoins] = useState(String(row.reward.coins || 0));
  const [item, setItem] = useState(row.reward.wardrobe?.[0] || "");
  const [mascot, setMascot] = useState(row.reward.mascot || "");
  const [days, setDays] = useState(String(row.reward.premium_days || 0));
  const [maxUses, setMaxUses] = useState(row.max_uses ? String(row.max_uses) : "");
  const [expires, setExpires] = useState(row.expires_at ? row.expires_at.slice(0, 10) : "");
  return (
    <article className="admin-card p-3">
      <b>{row.code}</b>
      <p className="text-xs text-[#f3f6ee]/70">{row.channel} · {tierNames[row.tier] || "Охват не указан"} · {row.active ? "Активен" : "Выключен"} · активаций {row.uses}</p>
      <div className="mt-2 grid grid-cols-2 gap-2">
        <input className="admin-field" value={coins} onChange={(event) => setCoins(event.target.value)} placeholder="Монеты" />
        <input className="admin-field" value={item} onChange={(event) => setItem(event.target.value)} placeholder="Вещь гардероба" />
        <input className="admin-field" value={mascot} onChange={(event) => setMascot(event.target.value)} placeholder="Спутник" />
        <input className="admin-field" value={days} onChange={(event) => setDays(event.target.value)} placeholder="Дни Premium" />
        <input className="admin-field" value={maxUses} onChange={(event) => setMaxUses(event.target.value)} placeholder="Лимит активаций" />
        <input className="admin-field" value={expires} onChange={(event) => setExpires(event.target.value)} placeholder="До даты ГГГГ-ММ-ДД" />
      </div>
      <div className="mt-2 flex gap-2">
        <button type="button" className="admin-btn h-10 flex-1" onClick={() => {
          void api<{ items: PromoRow[] }>(`/api/admin/promo-codes/${row.id}`, {
            method: "PATCH",
            body: JSON.stringify({
              coins: Number(coins || 0),
              wardrobe_item_id: item,
              secret_character_id: mascot,
              premium_days: Number(days || 0),
              max_uses: maxUses ? Number(maxUses) : 0,
              expires_at: expires || "",
              active: row.active,
            }),
          }).then((payload) => onSaved(payload.items)).catch((error: Error) => notify(error.message));
        }}>Сохранить</button>
        <button type="button" className="admin-choice h-10 flex-1" onClick={() => {
          void api<{ items: PromoRow[] }>(`/api/admin/promo-codes/${row.id}`, {
            method: "PATCH",
            body: JSON.stringify({ active: !row.active }),
          }).then((payload) => onSaved(payload.items)).catch((error: Error) => notify(error.message));
        }}>{row.active ? "Выключить" : "Включить"}</button>
      </div>
    </article>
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
  return "Статус не определён";
}
