import { useState } from "react";
import { api } from "../../api";
import { useApp } from "../../state";
import { StaffAccess } from "../../types";
import { OpenPeople, Payment, Stats, amount, format, paymentName, stamp, useRead } from "./shared";

type Buyer = { username: string; email: string; public_id: string };
type Order = Buyer & Payment & { order_id: string; user_id: number };
type Subscription = Buyer & { id: number; premium: boolean; premium_until: string };
type Staff = StaffAccess & { telegram_id: number; username: string };
type Entry = { id: number; action: string; actor: number; target: number; detail: string; at: string };
const buyer = (row: Buyer) => row.username ? "@" + row.username : row.email || row.public_id || "Без имени";

export function Money({stats, owner, people}: {stats: Stats; owner: boolean; people: OpenPeople}) {
  const [orders, showOrders] = useState(true);
  const payments = useRead<{payments: Order[]}>(orders ? "/api/admin/payments" : "");
  const subs = useRead<{subscriptions: Subscription[]}>(orders ? "" : "/api/admin/subscriptions");
  return <>
    <div className="adm-revenue">
      <div><small>Получено в рублях</small><strong>{format(stats.revenue_rub)} ₽</strong></div>
      <div><small>Telegram Stars</small><strong>{format(stats.stars_received)} ★</strong></div>
    </div>
    <p className="adm-muted">За всё время, до комиссий. Без тестовых и возвращённых платежей.</p>
    {!!stats.invalid_payments && <p role="alert">Требуют сверки · {stats.invalid_payments}</p>}
    {owner && <button className="adm-link" onClick={() => people("ending")}>Premium истекает в ближайшие 7 дней →</button>}
    <div className="adm-switch">
      <button aria-pressed={orders} onClick={() => showOrders(true)}>Заказы</button>
      <button aria-pressed={!orders} onClick={() => showOrders(false)}>Подписки</button>
    </div>
    <p className="adm-muted">{orders ? "Последние 40 заказов" : "До 40 подписок по сроку окончания"} · UTC</p>
    {payments.state || subs.state}
    <div className="adm-list">
      {payments.data?.payments.map(row => <button key={row.order_id} className="adm-entry" onClick={() => people("all", row.user_id)}>
        <span className="adm-spread"><bdi>{buyer(row)}</bdi><strong>{amount(row)}</strong></span>
        <small>{paymentName(row)} · {stamp(row.created_at)}</small>
      </button>)}
      {subs.data?.subscriptions.map(row => <button key={row.id} className="adm-entry" onClick={() => people("all", row.id)}>
        <span className="adm-spread"><bdi>{buyer(row)}</bdi><b>{row.premium ? "Активна" : "Истекла"}</b></span>
        <small>{stamp(row.premium_until)}</small>
      </button>)}
      {(!orders ? subs.data?.subscriptions.length === 0 : payments.data?.payments.length === 0) && <p className="adm-state">Пока нет записей</p>}
    </div>
  </>;
}

function Sender({onTest}: {onTest: () => void}) {
  const box = useRead<{configured: boolean; provider: string; mask: string; verification_enabled: boolean}>("/api/admin/mail");
  const [busy, lock] = useState(false);
  const [result, set] = useState("");
  async function send() {
    if (busy) return;
    lock(true);
    set("");
    try {
      await api("/api/admin/mail/test", {method:"POST"});
      set("Почтовый сервис принял письмо. Проверьте входящие и спам.");
    } catch (e) { set((e as Error).message); }
    finally { lock(false); onTest(); }
  }
  return <section>
    <h2>Почта партнёров</h2>
    {box.state}
    {box.data && <div className="adm-entry">
      {box.data.verification_enabled === false && <small>Заявки сразу поступают на проверку. Код из письма не требуется.</small>}
      {box.data.configured ? <>
        <strong>{box.data.provider} · {box.data.mask}</strong>
        <small>Тест придёт только на адрес отправителя.</small>
        <button type="button" className="adm-link" disabled={busy} onClick={send}>
          {busy ? "Отправляем…" : "Отправить тестовое письмо"}
        </button>
        {result && <p role="status">{result}</p>}
      </> : <>
        <strong>Отправитель не настроен</strong>
        {box.data.verification_enabled && <small>Настройте отправителя, чтобы партнёры могли получить код.</small>}
      </>}
    </div>}
  </section>;
}

const operations: Record<string, string> = {
  "mail.test": "Проверка почты",
  "admin.set": "Права администратора", "admin.remove": "Отозван доступ", "user.delete": "Удалён аккаунт",
  "premium.grant": "Выдан Premium", "partner.active": "Одобрен партнёр", "partner.rejected": "Отклонена заявка",
  "partner.tier": "Изменён уровень охвата", "commission.cancel": "Отмена начисления",
  "commission.fee": "Уточнена комиссия платёжного сервиса", "commission.review": "Сверить комиссию после удержания",
  "payout.destination": "Владелец просмотрел реквизиты выплаты",
  "partner.resume": "После проверки снята приостановка выплат",
  "payout.request": "Запрошена выплата", "payout.approved": "Одобрена выплата",
  "payout.rejected": "Отклонена выплата", "payout.paid": "Выплата отмечена как проведённая",
};
export function Team({access}: {access: StaffAccess}) {
  const owner = access.role === "owner";
  const {notify} = useApp();
  const staff = useRead<{admins: Staff[]}>("/api/admin/admins");
  const log = useRead<{items: Entry[]}>(owner ? "/api/admin/audit" : "");
  const [id, input] = useState("");
  const [pending, set] = useState<{id: number; action: "add" | "remove" | "invite" | "limit"}>();
  const [busy, lock] = useState(false);
  async function save() {
    if (!pending || busy) return;
    lock(true);
    try {
      if (pending.action === "remove") {
        await api("/api/admin/admins/" + pending.id, {method: "DELETE"});
      } else {
        await api("/api/admin/admins", {method: "POST", body: JSON.stringify({telegram_id: pending.id, can_invite: pending.action === "invite"})});
      }
      staff.refresh(); log.refresh(); input(""); notify("Права обновлены");
    } catch (e) { notify((e as Error).message); }
    finally { lock(false); set(undefined); }
  }
  return <>
    <h2>Команда</h2>
    {staff.state}
    {staff.data?.admins.map(row => <article key={row.telegram_id} className="adm-entry">
      <strong>{row.username && "@" + row.username + " · "}{row.telegram_id}</strong>
      <small>{row.role === "owner" ? "Владелец" : row.can_invite ? "Администратор · может приглашать" : "Администратор"}</small>
      {owner && row.role !== "owner" && <div className="adm-spread">
        <button className="adm-link" disabled={!!pending} onClick={() => set({id: row.telegram_id, action: row.can_invite ? "limit" : "invite"})}>{row.can_invite ? "Запретить приглашения" : "Разрешить приглашения"}</button>
        <button className="adm-link adm-danger" disabled={!!pending} onClick={() => set({id: row.telegram_id, action: "remove"})}>Отозвать</button>
      </div>}
    </article>)}
    {(owner || access.can_invite) && !pending && <div className="flex gap-2 mt-4">
      <input className="admin-field flex-1" placeholder="Telegram ID" aria-label="Telegram ID" inputMode="numeric" value={id} onChange={event => input(event.target.value)} />
      <button className="admin-btn px-4" disabled={!staff.data || !/^[1-9][0-9]{0,15}$/.test(id) || !Number.isSafeInteger(+id) || staff.data.admins.some(r => r.telegram_id === +id)} onClick={() => set({id: +id, action: "add"})}>Добавить</button>
    </div>}
    {pending && <div className="admin-card p-4 mt-4">
      <strong>{{add: "Добавить администратора", remove: "Отозвать доступ", invite: "Разрешить приглашения", limit: "Запретить приглашения"}[pending.action]} · {pending.id}?</strong>
      <div className="flex gap-2 mt-3">
        <button className="admin-choice" disabled={busy} onClick={() => set(undefined)}>Отмена</button>
        <button className="admin-btn flex-1" disabled={busy} onClick={save}>Подтвердить</button>
      </div>
    </div>}
    {owner && <Sender onTest={log.refresh}/>}
    {owner && <section>
      <h2>Журнал операций</h2>
      {log.state}
      {log.data?.items.length === 0 && <p className="adm-muted">Пока нет записей</p>}
      {log.data?.items.map(r => <div className="adm-entry" key={r.id}>
        <strong>{operations[r.action] || r.action} · № {r.target}</strong>
        <small>{stamp(r.at)} UTC · {r.actor || "Система"}</small>
        {!!r.detail && <small>{r.detail}</small>}
      </div>)}
    </section>}
  </>;
}
