import { useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ApiError } from "../api";
import "../partners.css";

const TOKEN = "yappo_partner_token";

type Offer = {
  bot_username: string;
  partners_bot_username?: string;
  share: string;
  hold_days: number;
  min_payout: string;
  month_rub: string;
  year_rub: string;
  month_share: string;
  year_share: string;
};

type LinkRow = { id: number; code: string; title: string; url: string; clicks: number; signups: number; purchases: number; earned: string };
type Profile = {
  status: string;
  channel?: string;
  audience?: number;
  frozen?: boolean;
  fraud_note?: string;
  payout_method?: string;
  payout_mask?: string;
  balances?: { available: string; held: string; paid: string; debt: string; next_hold_label: string };
  links?: LinkRow[];
  offer?: Offer;
};
type Dash = Profile & {
  funnel?: { clicks: number; signups: number; signup_rate: number; purchases: number; purchase_rate: number; click_to_purchase: number };
  earned_period?: string;
  earned_delta?: number | null;
  series?: { day: string; amount: string }[];
  period?: { start: string; end: string };
};
type Payout = { id: number; amount: string; method: string; mask: string; status: string; created_at: string; paid_at: string };

async function partnerApi<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = localStorage.getItem(TOKEN);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(path, { ...init, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(response.status, data.detail ?? data);
  return data as T;
}

function rub(value?: string | number) {
  const number = Number(value || 0);
  return `${new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 }).format(number)} ₽`;
}

function pageOf(path: string) {
  if (path.startsWith("/partners/payouts")) return "payouts";
  if (path.startsWith("/partners/materials")) return "materials";
  if (path.startsWith("/partners/dashboard") || path.startsWith("/partners/links")) return "dashboard";
  return "landing";
}

export function PartnersPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const page = pageOf(location.pathname);
  const [offer, setOffer] = useState<Offer | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [dash, setDash] = useState<Dash | null>(null);
  const [payouts, setPayouts] = useState<Payout[]>([]);
  const [authed, setAuthed] = useState(Boolean(localStorage.getItem(TOKEN)));
  const [note, setNote] = useState("");
  const [channel, setChannel] = useState("");
  const [audience, setAudience] = useState("");
  const [title, setTitle] = useState("");
  const [method, setMethod] = useState<"rub" | "ton">("rub");
  const [requisites, setRequisites] = useState("");

  useEffect(() => {
    partnerApi<Offer>("/api/partners/offer").then(setOffer).catch(() => undefined);
  }, []);

  const entering = useRef("");
  useEffect(() => {
    const token = new URLSearchParams(location.hash.slice(1)).get("token") || new URLSearchParams(location.search).get("token");
    if (!token || entering.current === token || location.pathname !== "/partners/enter") return;
    entering.current = token;
    window.history.replaceState(window.history.state, "", location.pathname);
    partnerApi<{ token: string }>("/api/partners/auth/link", { method: "POST", body: JSON.stringify({ token }) })
      .then((data) => {
        localStorage.setItem(TOKEN, data.token);
        setAuthed(true);
        navigate("/partners/dashboard", { replace: true });
      })
      .catch((error: Error) => setNote(error.message));
  }, [location.pathname, location.search, location.hash, navigate]);

  useEffect(() => {
    if (!authed || page === "landing") return;
    partnerApi<Dash>("/api/partners/me").then((data) => {
      setDash(data);
      setProfile(data);
    }).catch((error: Error) => setNote(error.message));
    if (page === "payouts") {
      partnerApi<{ items: Payout[]; profile: Profile }>("/api/partners/payouts").then((data) => {
        setPayouts(data.items);
        setProfile(data.profile);
      }).catch(() => undefined);
    }
  }, [authed, page]);

  useEffect(() => {
    const win = window as Window & { onTelegramAuth?: (user: Record<string, string | number>) => void };
    win.onTelegramAuth = (user) => {
      partnerApi<{ token: string }>("/api/partners/auth/widget", { method: "POST", body: JSON.stringify(user) })
        .then((data) => {
          localStorage.setItem(TOKEN, data.token);
          setAuthed(true);
          navigate("/partners/dashboard");
        })
        .catch((error: Error) => setNote(error.message));
    };
    return () => {
      delete win.onTelegramAuth;
    };
  }, [navigate]);

  const bot = offer?.bot_username || "YappoLang_Bot";
  const partnerBot = offer?.partners_bot_username || bot;
  const botHref = `https://t.me/${partnerBot}?start=partner`;

  return (
    <div className="partners">
      <header className="p-top">
        <a className="p-logo" href="/partners"><img src="/mascots/parrot-idle.webp" alt="" /> Yappo <span className="p-tag">ПАРТНЁРАМ</span></a>
        {page === "landing" ? (
          <>
            <nav className="p-nav">
              <a href="#how">Как это работает</a>
              <a href="#calc">Сколько можно заработать</a>
              <a href="#faq">Вопросы</a>
            </nav>
            <a className="p-tg" href={authed ? "/partners/dashboard" : botHref}>Войти через Telegram</a>
          </>
        ) : (
          <div className="p-account">
            <div>
              <b title={profile?.channel}>{profile?.channel || "Партнёр"}</b>
              <div className="p-muted" style={{ fontSize: 13 }}>{profile?.audience ? `${profile.audience.toLocaleString("ru-RU")} подписчиков` : ""}</div>
            </div>
            <button type="button" className="p-ghost" onClick={() => { localStorage.removeItem(TOKEN); setAuthed(false); navigate("/partners"); }}>Выйти</button>
          </div>
        )}
      </header>
      {page === "landing" && !authed && <div className="p-account-links">
        <a href="/partners/login">Войти по почте или телефону</a>
        <a href="/partners/register">Создать кабинет</a>
      </div>}
      {page === "landing" && note && <p className="p-muted" role="status">{note}</p>}
      {page === "landing" && <Landing offer={offer} bot={bot} authed={authed} onApply={() => authed ? navigate("/partners/dashboard") : window.location.assign(botHref)} />}
      {page !== "landing" && (
        <div className="p-layout">
          <aside className="p-side">
            <a className={page === "dashboard" ? "on" : ""} href="/partners/dashboard">Обзор</a>
            <a href="/partners/dashboard#links">Мои ссылки</a>
            <a className={page === "payouts" ? "on" : ""} href="/partners/payouts">Выплаты</a>
            <a className={page === "materials" ? "on" : ""} href="/partners/materials">Материалы для поста</a>
            <div className="p-card" style={{ marginTop: "auto", textAlign: "center" }}>
              <img src="/mascots/parrot-idle.webp" alt="" width={72} />
              <div>Нужны баннеры?</div>
              <div className="p-muted" style={{ fontSize: 12 }}>Готовые картинки и тексты для поста</div>
            </div>
          </aside>
          <main className="p-main">
            {note && <p className="p-muted">{note}</p>}
            {!authed && <p>Войдите через бота: откройте <a href={botHref}>@{partnerBot}</a>. Придёт одноразовая ссылка.</p>}
            {authed && profile?.status !== "active" && page !== "materials" && (
              <ApplyForm
                status={profile?.status || ""}
                channel={channel}
                audience={audience}
                onChannel={setChannel}
                onAudience={setAudience}
                onSubmit={async () => {
                  const data = await partnerApi<Profile>("/api/partners/apply", {
                    method: "POST",
                    body: JSON.stringify({ channel, audience: Number(audience || 0) }),
                  });
                  setProfile(data);
                  setNote(data.status === "pending" ? "Заявку получили. Обычно отвечаем в течение суток." : "");
                }}
              />
            )}
            {authed && profile?.status === "active" && page === "dashboard" && dash && (
              <Dashboard
                dash={dash}
                title={title}
                onTitle={setTitle}
                onCreate={async () => {
                  const data = await partnerApi<Profile>("/api/partners/links", { method: "POST", body: JSON.stringify({ title }) });
                  setProfile(data);
                  setDash({ ...dash, links: data.links });
                  setTitle("");
                }}
              />
            )}
            {authed && profile?.status === "active" && page === "payouts" && (
              <Payouts
                profile={profile}
                items={payouts}
                method={method}
                requisites={requisites}
                onMethod={setMethod}
                onRequisites={setRequisites}
                onSave={async () => {
                  const data = await partnerApi<Profile>("/api/partners/requisites", { method: "POST", body: JSON.stringify({ method, requisites }) });
                  setProfile(data);
                }}
                onAsk={async () => {
                  const data = await partnerApi<{ items: Payout[]; profile: Profile }>("/api/partners/payouts", { method: "POST", body: JSON.stringify({ amount: "" }) });
                  setPayouts(data.items);
                  setProfile(data.profile);
                  setNote("Заявку отправили. Обычно перевод занимает один-два рабочих дня.");
                }}
              />
            )}
            {page === "materials" && <Materials link={profile?.links?.[0]?.url || `https://t.me/${bot}`} />}
          </main>
          <nav className="p-bottom">
            <a className={page === "dashboard" ? "on" : ""} href="/partners/dashboard">Обзор</a>
            <a href="/partners/dashboard#links">Ссылки</a>
            <a className={page === "payouts" ? "on" : ""} href="/partners/payouts">Выплаты</a>
            <a className={page === "materials" ? "on" : ""} href="/partners/materials">Материалы</a>
          </nav>
        </div>
      )}
    </div>
  );
}

function Landing({ offer, bot, authed, onApply }: { offer: Offer | null; bot: string; authed: boolean; onApply: () => void }) {
  const [subs, setSubs] = useState(40000);
  const [rate, setRate] = useState(3);
  const [mix, setMix] = useState<"month" | "mix" | "year">("mix");
  const calc = useMemo(() => {
    const clicks = Math.round(subs * (rate / 100));
    const students = Math.round(clicks * 0.7);
    const purchases = Math.round(students * 0.06);
    const month = Number(offer?.month_share || 89.55);
    const year = Number(offer?.year_share || 899.55);
    const per = mix === "month" ? month : mix === "year" ? year : month * 0.7 + year * 0.3;
    return { clicks, students, purchases, per, income: purchases * per };
  }, [subs, rate, mix, offer]);
  return (
    <div className="p-wrap">
      <section className="p-hero">
        <div>
          <div className="p-kicker">ПАРТНЁРСКАЯ ПРОГРАММА YAPPO</div>
          <h1><span>50% чистой выручки</span> с каждой покупки</h1>
          <p className="p-lead">Рекомендуйте Yappo — приложение в Telegram, где Яппо помогает изучать шесть языков через диалоги. Подписчики покупают Premium по вашей ссылке, а половина чистой выручки — ваша. С каждой оплаты и с каждого продления.</p>
          <div style={{ display: "flex", gap: 12, marginTop: 22, flexWrap: "wrap" }}>
            <button type="button" className="p-tg" onClick={onApply}>{authed ? "Открыть кабинет" : "Стать партнёром"}</button>
            <a className="p-ghost" href="#calc">Посчитать доход</a>
          </div>
          <p className="p-muted">Вход через Telegram за минуту. Заявка рассматривается в течение суток. Если виджет не открылся, напишите /partner боту @{offer?.partners_bot_username || bot}.</p>
          <Widget bot={bot} />
          <div className="p-stats">
            <div><b className="h">50%</b><div className="p-muted">от чистой выручки</div></div>
            <div><b className="h">всё время</b><div className="p-muted">с покупок и продлений</div></div>
            <div><b className="h">от {rub(offer?.min_payout || 1000)}</b><div className="p-muted">минимальная выплата</div></div>
            <div><b className="h">2 раза</b><div className="p-muted">в месяц выплаты</div></div>
          </div>
        </div>
        <div className="p-art">
          <img src="/mascots/parrot-point.webp" alt="" />
          <div className="p-card p-float" style={{ left: 0, top: 10 }}>
            <div className="p-muted">ВАША ССЫЛКА</div>
            <div className="p-link">t.me/{bot}?start=p_…</div>
          </div>
          <div className="p-card p-float" style={{ right: 0, top: 180 }}>
            <div className="p-muted">ГОД PREMIUM · {rub(offer?.year_rub || 1999)}</div>
            <div className="h p-green">+ {rub(offer?.year_share || "899.55")}</div>
            <div className="p-muted">вам 50% после комиссии</div>
          </div>
        </div>
      </section>
      <section id="how" style={{ marginTop: 48 }}>
        <h2 className="h" style={{ textAlign: "center" }}>Как это работает</h2>
        <div className="p-grid3">
          <article className="p-card"><b>1. Получите ссылки</b><p className="p-muted">Войдите через Telegram и оставьте заявку. После одобрения в кабинете появятся ссылки вида t.me/{bot}?start=p_… — для поста, закрепа, сторис.</p></article>
          <article className="p-card"><b>2. Расскажите о Yappo</b><p className="p-muted">Кто перешёл по ссылке и впервые открыл Yappo, закрепляется за вами навсегда. В кабинете видно переходы, регистрации и покупки.</p></article>
          <article className="p-card"><b>3. Получайте 50%</b><p className="p-muted">С каждой покупки и продления начисляется 50% чистой выручки. Через {offer?.hold_days || 14} дней сумма доступна к выводу на карту, по СБП или в USDT (TON).</p></article>
        </div>
      </section>
      <section id="calc" className="p-card p-calc">
        <div>
          <h2 className="h">Сколько можно заработать</h2>
          <p className="p-muted">Примерный расчёт. Реальный доход зависит от аудитории и отклика.</p>
          <label>Подписчиков в канале <b style={{ float: "right" }}>{subs.toLocaleString("ru-RU")}</b></label>
          <input className="p-slider" type="range" min={1000} max={200000} step={1000} value={subs} onChange={(event) => setSubs(Number(event.target.value))} />
          <label>Доля подписчиков, которая перейдёт <b style={{ float: "right" }}>{rate}%</b></label>
          <input className="p-slider" type="range" min={1} max={15} value={rate} onChange={(event) => setRate(Number(event.target.value))} />
          <div className="p-seg" style={{ marginTop: 16 }}>
            <button type="button" className={mix === "month" ? "on" : ""} onClick={() => setMix("month")}>Месяц · {rub(offer?.month_rub || 199)}</button>
            <button type="button" className={mix === "mix" ? "on" : ""} onClick={() => setMix("mix")}>Вперемешку</button>
            <button type="button" className={mix === "year" ? "on" : ""} onClick={() => setMix("year")}>Год · {rub(offer?.year_rub || 1999)}</button>
          </div>
          <div className="p-stats">
            <div><div className="p-muted">Переходов</div><b>{calc.clicks.toLocaleString("ru-RU")}</b></div>
            <div><div className="p-muted">Новых учеников</div><b>≈ {calc.students.toLocaleString("ru-RU")}</b></div>
            <div><div className="p-muted">Покупок</div><b>≈ {calc.purchases}</b></div>
            <div><div className="p-muted">Средний чек партнёру</div><b>≈ {rub(calc.per)}</b></div>
          </div>
        </div>
        <div className="p-income">
          <div className="p-kicker">ПРИМЕР РАСЧЁТА</div>
          <div className="h" style={{ fontSize: "clamp(22px,6vw,42px)" }}>≈ {rub(calc.income)}</div>
          <p className="p-muted">Месяц Premium ≈ {rub(offer?.month_share)} за покупку</p>
          <p className="p-muted">Год Premium ≈ {rub(offer?.year_share)} за покупку</p>
          <p className="p-green">Продления месяца тоже 50%</p>
          <button type="button" className="p-gold" onClick={onApply}>Стать партнёром</button>
        </div>
      </section>
      <section id="faq" style={{ marginTop: 36 }}>
        <h2 className="h" style={{ textAlign: "center" }}>Частые вопросы</h2>
        <div className="p-faq" style={{ marginTop: 16 }}>
          <article className="p-card"><b>Что такое «чистая выручка»?</b><p className="p-muted">Сумма покупки за вычетом комиссии платёжной системы: RollyPay для карты и СБП или Telegram для оплаты звёздами.</p></article>
          <article className="p-card"><b>Почему вывод через {offer?.hold_days || 14} дней?</b><p className="p-muted">Это срок, за который может прийти возврат. Если покупателю вернули деньги, начисление по этой покупке отменяется.</p></article>
          <article className="p-card"><b>Можно несколько ссылок?</b><p className="p-muted">Да, сколько угодно: отдельная ссылка на каждый пост или канал, чтобы видеть, что сработало лучше.</p></article>
          <article className="p-card"><b>Как быстро одобряют заявку?</b><p className="p-muted">Обычно в течение суток. Статус заявки можно проверить в кабинете.</p></article>
        </div>
      </section>
      <footer className="p-muted" style={{ marginTop: 28, display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <span>© 2026 Yappo · @{bot}</span>
        <span>Поддержка @vraelstudio</span>
      </footer>
    </div>
  );
}

function Widget({ bot }: { bot: string }) {
  useEffect(() => {
    const holder = document.getElementById("tg-login");
    if (!holder || holder.childElementCount) return;
    const script = document.createElement("script");
    script.async = true;
    script.src = "https://telegram.org/js/telegram-widget.js?22";
    script.setAttribute("data-telegram-login", bot);
    script.setAttribute("data-size", "large");
    script.setAttribute("data-onauth", "onTelegramAuth(user)");
    script.setAttribute("data-request-access", "write");
    holder.appendChild(script);
  }, [bot]);
  return <div id="tg-login" style={{ marginTop: 12 }} />;
}

function ApplyForm(props: { status: string; channel: string; audience: string; onChannel: (v: string) => void; onAudience: (v: string) => void; onSubmit: () => Promise<void> }) {
  return (
    <form className="p-card" style={{ maxWidth: 520 }} onSubmit={(event) => { event.preventDefault(); void props.onSubmit(); }}>
      <h2 className="h">{props.status === "pending" ? "Заявка на проверке" : "Заявка партнёра"}</h2>
      <p className="p-muted">{props.status === "pending" ? "После одобрения здесь появятся ваши ссылки и статистика." : "Напишите канал, откуда пойдут ученики."}</p>
      {props.status !== "pending" && (
        <>
          <input className="p-field" placeholder="Название канала" value={props.channel} onChange={(event) => props.onChannel(event.target.value)} />
          <input className="p-field" style={{ marginTop: 8 }} placeholder="Подписчиков, примерно" value={props.audience} onChange={(event) => props.onAudience(event.target.value)} />
          <button className="p-btn green" style={{ marginTop: 12 }} type="submit">Отправить заявку</button>
        </>
      )}
    </form>
  );
}

function Dashboard({ dash, title, onTitle, onCreate }: { dash: Dash; title: string; onTitle: (v: string) => void; onCreate: () => Promise<void> }) {
  const series = dash.series || [];
  const max = Math.max(1, ...series.map((item) => Number(item.amount)));
  const points = series.map((item, index) => {
    const x = series.length <= 1 ? 0 : (index / (series.length - 1)) * 100;
    const y = 100 - (Number(item.amount) / max) * 80;
    return `${x},${y}`;
  }).join(" ");
  const funnel = dash.funnel;
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
        <div>
          <h2 className="h">Обзор</h2>
          <p className="p-muted">Ваша доля — 50% чистой выручки с покупок по вашим ссылкам</p>
        </div>
        <form onSubmit={(event) => { event.preventDefault(); void onCreate(); }} style={{ display: "flex", gap: 8 }}>
          <input className="p-field" placeholder="Название ссылки" value={title} onChange={(event) => onTitle(event.target.value)} />
          <button className="p-btn green" type="submit">Создать ссылку</button>
        </form>
      </div>
      {dash.frozen && <p className="p-chip r">Выплаты на паузе: {dash.fraud_note || "проверяем переходы"}</p>}
      <div className="p-kpis" style={{ marginTop: 16 }}>
        <article className="p-card"><div className="p-muted">Доступно к выводу</div><b className="p-green">{rub(dash.balances?.available)}</b><a className="p-btn green" href="/partners/payouts">Вывести</a></article>
        <article className="p-card"><div className="p-muted">На удержании · 14 дней</div><b className="p-goldc">{rub(dash.balances?.held)}</b><div className="p-muted">{dash.balances?.next_hold_label ? `Ближайшее начисление ${dash.balances.next_hold_label}` : "Пока пусто"}</div></article>
        <article className="p-card"><div className="p-muted">Заработано за период</div><b>{rub(dash.earned_period)}</b>{dash.earned_delta != null && <div className="p-green">{dash.earned_delta > 0 ? "↑" : "↓"} {dash.earned_delta}% к прошлому периоду</div>}</article>
        <article className="p-card"><div className="p-muted">Выплачено</div><b>{rub(dash.balances?.paid)}</b><div className="p-muted">{Number(dash.balances?.debt) > 0 ? `Удержано за возвраты ${rub(dash.balances?.debt)}` : "Долгов нет"}</div></article>
      </div>
      <div className="p-split">
        <article className="p-card">
          <b>Воронка</b>
          <p>Переходы по ссылкам <b style={{ float: "right" }}>{funnel?.clicks || 0}</b></p>
          <p>Регистрации <b style={{ float: "right" }}>{funnel?.signups || 0} · {funnel?.signup_rate || 0}%</b></p>
          <p>Покупки <b style={{ float: "right" }}>{funnel?.purchases || 0} · {funnel?.purchase_rate || 0}%</b></p>
          <p className="p-muted">Из перехода в покупку {funnel?.click_to_purchase || 0}%</p>
        </article>
        <article className="p-card">
          <b>Доход по дням</b>
          <svg className="p-chart" viewBox="0 0 100 100" preserveAspectRatio="none">
            <polyline fill="none" stroke="#6bf5a0" strokeWidth="2" points={points || "0,100 100,100"} />
          </svg>
        </article>
      </div>
      <article className="p-card" id="links" style={{ marginTop: 12, overflowX: "auto" }}>
        <b>Мои ссылки · {dash.links?.length || 0}</b>
        <table className="p-table">
          <thead><tr><th>Название</th><th>Ссылка</th><th>Переходы</th><th>Регистрации</th><th>Покупки</th><th>Заработано</th></tr></thead>
          <tbody>
            {(dash.links || []).map((link) => (
              <tr key={link.id}>
                <td>{link.title}</td>
                <td><button type="button" className="p-link" onClick={() => void navigator.clipboard.writeText(link.url)}>{link.url.replace("https://", "")}</button>
                  <CampaignQR link={link} />
                </td>
                <td>{link.clicks}</td>
                <td>{link.signups}</td>
                <td>{link.purchases}</td>
                <td className="p-green">{rub(link.earned)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </article>
    </div>
  );
}

function Payouts(props: {
  profile: Profile;
  items: Payout[];
  method: "rub" | "ton";
  requisites: string;
  onMethod: (v: "rub" | "ton") => void;
  onRequisites: (v: string) => void;
  onSave: () => Promise<void>;
  onAsk: () => Promise<void>;
}) {
  const box = props.profile.balances;
  return (
    <div>
      <h2 className="h">Выплаты</h2>
      <p className="p-muted">Выплаты 1-го и 15-го числа. Начисление становится доступным через 14 дней после покупки.</p>
      <div className="p-split">
        <article className="p-card">
          <div className="p-muted">Доступно к выводу</div>
          <b className="h p-green" style={{ fontSize: 32 }}>{rub(box?.available)}</b>
          <p className="p-muted">Минимальная сумма вывода — 1 000 ₽</p>
          <p>На удержании <b className="p-goldc">{rub(box?.held)}</b></p>
          <p>Выплачено всего <b>{rub(box?.paid)}</b></p>
          <button type="button" className="p-btn green" onClick={() => void props.onAsk()}>Запросить выплату</button>
          <p className="p-muted">Заявка уходит владельцу Yappo. Обычно выплата приходит в течение 1–2 рабочих дней.</p>
        </article>
        <article className="p-card">
          <b>Способ выплаты</b>
          <p className="p-muted">Можно изменить до запроса выплаты. Сейчас: {props.profile.payout_mask || "не указан"}</p>
          <div className="p-seg">
            <button type="button" className={props.method === "rub" ? "on" : ""} onClick={() => props.onMethod("rub")}>Карта или СБП</button>
            <button type="button" className={props.method === "ton" ? "on" : ""} onClick={() => props.onMethod("ton")}>USDT в сети TON</button>
          </div>
          <input className="p-field" style={{ marginTop: 10 }} placeholder={props.method === "ton" ? "Адрес кошелька" : "Карта или телефон СБП"} value={props.requisites} onChange={(event) => props.onRequisites(event.target.value)} />
          <button type="button" className="p-ghost" style={{ marginTop: 8 }} onClick={() => void props.onSave()}>Сохранить реквизиты</button>
        </article>
      </div>
      <article className="p-card" style={{ marginTop: 12, overflowX: "auto" }}>
        <b>История выплат</b>
        <table className="p-table">
          <thead><tr><th>Запрошена</th><th>Сумма</th><th>Способ</th><th>Статус</th><th>Выплачена</th></tr></thead>
          <tbody>
            {props.items.map((item) => (
              <tr key={item.id}>
                <td>{item.created_at}</td>
                <td>{rub(item.amount)}</td>
                <td>{item.mask}</td>
                <td><span className={`p-chip ${item.status === "paid" ? "g" : item.status === "rejected" ? "r" : "y"}`}>{labelStatus(item.status)}</span></td>
                <td>{item.paid_at || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </article>
    </div>
  );
}

function labelStatus(status: string) {
  if (status === "paid") return "Выплачено";
  if (status === "approved") return "Одобрено";
  if (status === "rejected") return "Отклонено";
  return "На проверке";
}

function CampaignQR({ link }: { link: LinkRow }) {
  const [failed, setFailed] = useState(false);
  async function download() {
    try {
      const { default: qrcode } = await import("qrcode-generator");
      const qr = qrcode(0, "M");
      qr.addData(link.url);
      qr.make();
      const anchor = document.createElement("a");
      anchor.href = qr.createDataURL(10, 40);
      anchor.download = `yappo-${link.code}.gif`;
      anchor.click();
    } catch {
      setFailed(true);
    }
  }
  return <button type="button" className="p-link block" onClick={() => void download()}>
    {failed ? "Повторить загрузку QR" : "Скачать QR"}
  </button>;
}

function Materials({ link }: { link: string }) {
  const text = `Яппо — английский в Telegram, с попугаем, который отвечает вслух.\nМесяц Premium 199 ₽, год 1 999 ₽.\n${link}`;
  return (
    <article className="p-card">
      <h2 className="h">Материалы для поста</h2>
      <p className="p-muted">Создай отдельную ссылку для каждой площадки. В разделе «Мои ссылки» скачай QR для печати или скопируй адрес кампании в пост.</p>
      <img src="/mascots/parrot-point.webp" alt="" width={160} />
      <pre style={{ whiteSpace: "pre-wrap" }}>{text}</pre>
      <button type="button" className="p-btn green" onClick={() => void navigator.clipboard.writeText(text)}>Скопировать текст</button>
    </article>
  );
}
