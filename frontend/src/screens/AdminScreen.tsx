import { useEffect, useState } from "react";
import { api } from "../api";
import { useApp } from "../state";
import { AdminPartners } from "./AdminPartners";

type Tab = "stats" | "people" | "money" | "channel" | "partners";

interface Stats {
  users: number;
  new_today: number;
  new_7d: number;
  dau: number;
  wau: number;
  mau: number;
  stars_received: number;
  invalid_payments: number;
  completed_lessons: number;
  pilot?: { opened:number; first:number; finished:number; daily:number; passed:number };
  first_lesson_percent: number | null;
  campaigns?: { source: string; label: string; registered: number; onboarded: number; learned: number }[];
  retention: Record<string, { cohort: number; returned: number; percent: number | null }>;
  premium: number;
  revenue_rub: number;
}

interface DayPoint {
  date: string;
  count: number;
}

interface Card {
  id: number;
  public_id: string;
  name: string;
  email: string;
  username: string;
  telegram_id: number | null;
  level: number;
  streak: number;
  premium: boolean;
  premium_until: string | null;
  payments: { amount: string; status: string; plan: string }[];
}

interface StaffRow {
  telegram_id: number;
  username: string;
  role: string;
  can_invite: boolean;
}

const TABS: { id: Tab; label: string }[] = [
  { id: "stats", label: "Статистика" },
  { id: "people", label: "Люди" },
  { id: "money", label: "Деньги" },
  { id: "channel", label: "Канал" },
  { id: "partners", label: "Партнёры" },
];

export function AdminScreen() {
  const { user, error, notify } = useApp();
  const [tab, setTab] = useState<Tab>("stats");
  const [log, setLog] = useState<{id: number; action: string; actor: number; target: number; detail: string; at: string}[]>();
  const [stats, setStats] = useState<Stats | null>(null);
  const [days, setDays] = useState<DayPoint[]>([]);
  const [channel, setChannel] = useState("@yappolang");
  const [query, setQuery] = useState("");
  const [cards, setCards] = useState<Card[]>([]);
  const [picked, setPicked] = useState<Card | null>(null);
  const [grantDays, setGrantDays] = useState(30);
  const [payments, setPayments] = useState<{ amount: string; currency?: string; status: string; email: string; plan: string; username?: string }[]>([]);
  const [subs, setSubs] = useState<{ id: number; email: string; username: string; name?: string; premium: boolean; premium_until: string | null }[]>([]);
  const [admins, setAdmins] = useState<StaffRow[]>([]);
  const [inviteId, setInviteId] = useState("");
  const [post, setPost] = useState("");
  const [photo, setPhoto] = useState<File | null>(null);
  const [photoUrl, setPhotoUrl] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [sending, setSending] = useState(false);
  const access = user?.access;

  async function loadLog() {
    try {
      const result = await api<{ items: NonNullable<typeof log> }>("/api/admin/audit");
      setLog(result.items);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "Журнал не загрузился");
    }
  }

  useEffect(() => {
    if (!access) return;
    api<Stats>("/api/admin/stats").then(setStats).catch((reason: Error) => notify(reason.message));
    api<{ days: DayPoint[]; channel?: string }>("/api/admin/stats/days").then((data) => {
      setDays(data.days);
      if (data.channel) setChannel(data.channel);
    }).catch(() => undefined);
    api<{ payments: typeof payments }>("/api/admin/payments").then((data) => setPayments(data.payments)).catch(() => undefined);
    api<{ subscriptions: typeof subs }>("/api/admin/subscriptions").then((data) => setSubs(data.subscriptions)).catch(() => undefined);
    api<{ admins: StaffRow[] }>("/api/admin/admins").then((data) => setAdmins(data.admins)).catch(() => undefined);
  }, [access?.role]);

  useEffect(() => {
    if (!photo) {
      setPhotoUrl("");
      return;
    }
    const url = URL.createObjectURL(photo);
    setPhotoUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  if (!user || !access) {
    return (
      <div className="grid min-h-dvh place-items-center px-6 text-center">
        <div>
          <h1 className="font-display text-4xl">Нет доступа</h1>
          <p className="mt-2 text-sm text-[#f3f6ee]/70">{error || "Эта панель только для администраторов Yappo."}</p>
        </div>
      </div>
    );
  }

  async function search() {
    const data = await api<{ users: Card[] }>(`/api/admin/users?q=${encodeURIComponent(query)}`);
    setCards(data.users);
    setPicked(data.users[0] || null);
  }

  async function grant() {
    if (!picked) return;
    const card = await api<Card>(`/api/admin/users/${picked.id}/premium`, {
      method: "POST",
      body: JSON.stringify({ days: grantDays }),
    });
    setPicked(card);
    notify(`Premium до ${card.premium_until || ""}`);
  }

  async function removeUser() {
    if (!picked) return;
    await api(`/api/admin/users/${picked.id}`, { method: "DELETE" });
    setPicked(null);
    setCards((items) => items.filter((item) => item.id !== picked.id));
    notify("Аккаунт удалён");
  }

  async function addAdmin(canInvite: boolean) {
    const telegramId = Number(inviteId);
    if (!telegramId) return;
    await api("/api/admin/admins", {
      method: "POST",
      body: JSON.stringify({ telegram_id: telegramId, can_invite: canInvite }),
    });
    if (canInvite) await api(`/api/admin/admins/${telegramId}/invite`, { method: "POST" });
    const data = await api<{ admins: StaffRow[] }>("/api/admin/admins");
    setAdmins(data.admins);
    setInviteId("");
  }

  async function sendPost(path: string) {
    const body = new FormData();
    body.append("text", post);
    if (photo) body.append("photo", photo);
    setSending(true);
    try {
      await api(path, { method: "POST", body });
      notify(path.endsWith("preview") ? "Пост отправлен тебе в бот" : `Опубликовано в ${channel}`);
      setConfirming(false);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="min-h-dvh px-4 pb-28 pt-[max(16px,env(safe-area-inset-top))]">
      <p className="text-[11px] uppercase tracking-[0.16em] text-[#c6f54a]">Yappo admin</p>
      <h1 className="font-display text-4xl">{TABS.find((item) => item.id === tab)?.label}</h1>
      <p className="text-xs text-[#f3f6ee]/60">{access.role === "owner" ? "Владелец" : "Администратор"}</p>

      {tab === "stats" && stats && (
        <div className="mt-4">
          <div className="grid grid-cols-2 gap-2 text-sm">
            <Stat label="Пользователи" value={stats.users} />
            <Stat label="Новые сегодня" value={stats.new_today} />
            <Stat label="За 7 дней" value={stats.new_7d} />
            <Stat label="Активны за сутки" value={stats.dau} />
            <Stat label="Активны за 7 дней" value={stats.wau} />
            <Stat label="Активны за 30 дней" value={stats.mau} />
            <Stat label="Пройдено уроков" value={stats.completed_lessons} />
            <Stat label="Прошли первый урок" value={stats.first_lesson_percent == null ? "—" : stats.first_lesson_percent + "%"} />
            <Stat label="Получено Stars" value={stats.stars_received} />
            <Stat label="Premium" value={stats.premium} />
            <Stat label="Выручка ₽" value={stats.revenue_rub} />
          </div>
          {stats.pilot && <section>
            <h2 className="mt-5 font-display text-xl">Как проходят практику</h2>
            <p className="my-2 text-sm">Уникальные ученики за всё время, без демо-аккаунтов</p>
            <article className="admin-card my-2 p-3 text-sm">
              <strong>Лондон</strong>
              <p>Открыли поездку · {stats.pilot.opened} / Прошли первую остановку · {stats.pilot.first} / Завершили · {stats.pilot.finished}</p>
              <strong>Диалог дня</strong>
              <p>Ответили · {stats.pilot.daily} / Прошли хотя бы раз · {stats.pilot.passed}</p>
            </article>
          </section>}
          <h2 className="mt-5 font-display text-xl">Откуда пришли ученики</h2>
          <p className="my-2 text-sm">Первый запуск бота по рекламной ссылке · за всё время</p>
          {!stats.campaigns?.length && <p className="text-sm">Пока нет регистраций с меткой</p>}
          {stats.campaigns?.map(item => (
            <article key={item.source} className="admin-card my-2 p-3 text-sm">
              <strong>{item.label}</strong>
              <p>Регистрации · {item.registered} / Настроили профиль · {item.onboarded} / Прошли урок · {item.learned}</p>
            </article>
          ))}
          <h2 className="mt-5 font-display text-xl">Продолжили обучение вчера</h2>
          <p className="my-2 text-sm">Новый урок или сцена в указанный день после регистрации, по UTC</p>
          {stats.invalid_payments > 0 && <p role="alert">Требуют сверки · {stats.invalid_payments}</p>}
          {access.role === "owner" && <details className="admin-card my-3 p-3" onToggle={event => {
            if (event.currentTarget.open) void loadLog();
          }}>
            <summary>Журнал операций</summary>
            {log?.length === 0 && <p className="mt-2 text-xs">Записей пока нет</p>}
            {log?.map(item => <article key={item.id} className="mt-3 break-words text-xs">
              <strong>{item.action} · № {item.target}</strong>
              <p>{item.at.slice(0, 19).replace("T", " ")} UTC · {item.actor || "Система"}</p>
              <p>{item.detail}</p>
            </article>)}
          </details>}
          {Object.entries(stats.retention || {}).map(([day, item]) =>
            <p key={day}>{day.toUpperCase()} · {item.percent == null ? "нет регистраций" : `${item.percent}% (${item.returned} из ${item.cohort})`}</p>)}
          <h2 className="mt-5 font-display text-2xl">Новые за неделю</h2>
          <WeekChart days={days} />
        </div>
      )}

      {tab === "people" && (
        <div className="mt-4">
          <form className="flex gap-2" onSubmit={(event) => { event.preventDefault(); void search().catch((reason: Error) => notify(reason.message)); }}>
            <input className="admin-field flex-1" placeholder="ID, почта, @username, YP-" value={query} onChange={(event) => setQuery(event.target.value)} />
            <button className="admin-btn h-12 px-4" type="submit">Найти</button>
          </form>
          <div className="mt-2 grid gap-2">
            {cards.map((card) => (
              <button key={card.id} type="button" className={`admin-choice ${picked?.id === card.id ? "on" : ""}`} onClick={() => setPicked(card)}>
                {card.public_id || card.id} · {card.email || card.username || card.name}
              </button>
            ))}
          </div>
          {picked && (
            <article className="admin-card mt-3 p-4 text-sm">
              <div className="font-display text-2xl">{picked.name || "Без имени"}</div>
              <p>ID {picked.id} · {picked.public_id}</p>
              <p>Почта: {picked.email || "—"}</p>
              <p>Telegram: {picked.username ? `@${picked.username}` : "—"} {picked.telegram_id || ""}</p>
              <p>Уровень {picked.level} · серия {picked.streak}</p>
              <p>Premium: {picked.premium ? "активен" : "нет"}{picked.premium_until ? ` до ${picked.premium_until.slice(0, 10)}` : ""}</p>
              {access.role === "owner" && <div className="mt-3 flex gap-2">
                <input className="admin-field w-24" type="number" min={1} value={grantDays} onChange={(event) => setGrantDays(Number(event.target.value))} />
                <button className="admin-btn h-12 flex-1" type="button" onClick={() => void grant().catch((reason: Error) => notify(reason.message))}>Выдать дни</button>
              </div>}
              {access.role === "owner" && (
                <button type="button" className="mt-3 text-sm text-rose-200" onClick={() => void removeUser().catch((reason: Error) => notify(reason.message))}>Удалить аккаунт</button>
              )}
            </article>
          )}
          <h2 className="mt-6 font-display text-2xl">Доступ</h2>
          <ul className="mt-2 space-y-1 text-xs text-[#f3f6ee]/75">
            {admins.map((row) => (
              <li key={row.telegram_id}>{row.role} · {row.telegram_id} {row.can_invite ? "· приглашает" : ""}</li>
            ))}
          </ul>
          {(access.role === "owner" || access.can_invite) && (
            <div className="mt-3 grid gap-2">
              <input className="admin-field" placeholder="Telegram id" value={inviteId} onChange={(event) => setInviteId(event.target.value)} />
              <button className="admin-btn h-12" type="button" onClick={() => void addAdmin(false).catch((reason: Error) => notify(reason.message))}>Добавить администратора</button>
            </div>
          )}
        </div>
      )}

      {tab === "money" && (
        <div className="mt-4 space-y-5">
          <section>
            <h2 className="font-display text-2xl">Подписки</h2>
            <ul className="mt-2 space-y-2 text-sm">
              {subs.length === 0 && <li className="text-[#f3f6ee]/50">Пока нет</li>}
              {subs.map((row) => (
                <li key={row.id} className="admin-card px-3 py-2">
                  {row.email || row.username || row.name || row.id}
                  <span className="mt-1 block text-xs text-[#c6f54a]">{row.premium ? "активна" : "истекла"}{row.premium_until ? ` · ${row.premium_until.slice(0, 10)}` : ""}</span>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2 className="font-display text-2xl">Платежи</h2>
            <ul className="mt-2 space-y-2 text-sm">
              {payments.length === 0 && <li className="text-[#f3f6ee]/50">Пока нет</li>}
              {payments.map((row, index) => (
                <li key={`${row.email}-${index}`} className="admin-card px-3 py-2">
                  {row.amount} {row.currency === "XTR" ? "⭐" : "₽"} · {row.plan} · {row.status}
                  <span className="mt-1 block text-xs text-[#f3f6ee]/60">{row.email || row.username || "—"}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}

      {tab === "partners" && <AdminPartners notify={notify} />}

      {tab === "channel" && (
        <div className="mt-4">
          <label className="text-xs text-[#f3f6ee]/60" htmlFor="channel-post">Текст поста</label>
          <textarea id="channel-post" className="admin-field mt-1 min-h-32 w-full" value={post} onChange={(event) => setPost(event.target.value)} placeholder="Что публикуем в канал" />
          <label className="admin-choice mt-2 block cursor-pointer">
            {photo ? photo.name : "Фото, если нужно"}
            <input className="sr-only" type="file" accept="image/*" onChange={(event) => setPhoto(event.target.files?.[0] || null)} />
          </label>
          <p className="mt-4 text-xs uppercase tracking-[0.14em] text-[#c6f54a]">Как увидят в канале</p>
          <article className="admin-card mt-2 overflow-hidden">
            {photoUrl && <img src={photoUrl} alt="" className="max-h-56 w-full object-cover" />}
            <div className="p-4">
              <div className="text-xs text-[#c6f54a]">{channel}</div>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed">{post || "Текст появится здесь"}</p>
            </div>
          </article>
          <div className="mt-4 grid gap-2">
            <button className="admin-btn h-12" type="button" disabled={sending || !post.trim()} onClick={() => void sendPost("/api/admin/channel/preview").catch((reason: Error) => notify(reason.message))}>
              Предпросмотр мне
            </button>
            <button className="admin-btn h-12" type="button" disabled={sending || !post.trim()} onClick={() => setConfirming(true)}>
              Опубликовать в {channel}
            </button>
          </div>
        </div>
      )}

      {confirming && (
        <div className="fixed inset-0 z-40 grid place-items-end bg-black/60 px-4 pb-28">
          <div className="admin-card w-full p-4">
            <p className="font-display text-2xl">Опубликовать этот пост в {channel}?</p>
            <p className="mt-1 text-sm text-[#f3f6ee]/70">Его увидят подписчики канала.</p>
            <div className="mt-4 grid grid-cols-2 gap-2">
              <button type="button" className="admin-choice" onClick={() => setConfirming(false)}>Отмена</button>
              <button type="button" className="admin-btn h-12" disabled={sending} onClick={() => void sendPost("/api/admin/channel/publish").catch((reason: Error) => notify(reason.message))}>Опубликовать</button>
            </div>
          </div>
        </div>
      )}

      <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-[#c6f54a]/20 bg-[#07110c]/95 px-2 pb-[max(8px,env(safe-area-inset-bottom))] pt-2 backdrop-blur">
        <div className="mx-auto grid max-w-[480px] grid-flow-col auto-cols-fr gap-1">
          {TABS.filter(item => item.id !== "partners" || access.role === "owner").map((item) => (
            <button key={item.id} type="button" className={`rounded-2xl px-1 py-2 text-[11px] ${tab === item.id ? "bg-[#c6f54a] text-[#10210a]" : "text-[#f3f6ee]/70"}`} onClick={() => setTab(item.id)}>
              {item.label}
            </button>
          ))}
        </div>
      </nav>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="admin-card p-3">
      <div className="text-[11px] text-[#f3f6ee]/60">{label}</div>
      <div className="font-display text-2xl">{value}</div>
    </div>
  );
}

function WeekChart({ days }: { days: DayPoint[] }) {
  if (!days.length) return <p className="mt-2 text-sm text-[#f3f6ee]/50">Пока нет точек</p>;
  const max = Math.max(1, ...days.map((day) => day.count));
  const width = 320;
  const height = 120;
  const step = days.length > 1 ? width / (days.length - 1) : width;
  const points = days.map((day, index) => {
    const x = index * step;
    const y = height - 12 - (day.count / max) * (height - 24);
    return `${x},${y}`;
  }).join(" ");
  return (
    <div className="admin-card mt-2 p-3">
      <svg viewBox={`0 0 ${width} ${height}`} className="h-32 w-full" role="img" aria-label="Новые за неделю">
        <polyline fill="none" stroke="#c6f54a" strokeWidth="3" points={points} />
        {days.map((day, index) => {
          const x = index * step;
          const y = height - 12 - (day.count / max) * (height - 24);
          return <circle key={day.date} cx={x} cy={y} r="3.5" fill="#f3f6ee" />;
        })}
      </svg>
      <div className="mt-1 flex justify-between text-[10px] text-[#f3f6ee]/50">
        {days.map((day) => (
          <span key={day.date}>{day.date.slice(8)} · {day.count}</span>
        ))}
      </div>
    </div>
  );
}
