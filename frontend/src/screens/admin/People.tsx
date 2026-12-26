import { useState } from "react";
import { ArrowLeftIcon } from "@phosphor-icons/react/dist/csr/ArrowLeft";
import { ArrowRightIcon } from "@phosphor-icons/react/dist/csr/ArrowRight";
import { MagnifyingGlassIcon } from "@phosphor-icons/react/dist/csr/MagnifyingGlass";
import { CopyIcon } from "@phosphor-icons/react/dist/csr/Copy";
import { XIcon } from "@phosphor-icons/react/dist/csr/X";
import { api } from "../../api";
import { useApp } from "../../state";
import { Avatar, Person, PersonRow, Pairs, Page, Payment, useRead, amount, paymentName, stamp, languages, format, who } from "./shared";

const segments: Record<string, string> = {
  all: "Все", today: "Сегодня", week: "За неделю", named: "С @ником", unnamed: "Без @ника",
  premium: "Premium", active: "Учились за сутки", newbie: "Без уроков", learned: "Прошли урок",
  onboarded: "Есть профиль", ending: "Premium истекает за 7 дней", email: "Только почта",
};
const levels: Record<string, string> = { start: "С нуля", base: "Базовый", confident: "Уверенный" };
interface Facts {
  lessons_completed: number; lesson_mistakes: number; review_phrases: number; achievements: number; words: number;
  chats: number; call_turns: number; source_label: string; paid_count: number; paid_rub: string; paid_stars: number;
  invalid_payments: number; coins: number; daily_goal: number; placement_level: string; cefr: string;
  reminders_on: boolean; voice_enabled: boolean;
  recent_lessons: { title: string; completed_at: string; mistakes: number; xp: number }[];
}
type Card = Person & { email: string; payments: Payment[] } & Partial<Facts>;

export type Target = { segment: string; id?: number; language?: string };
export function People({ owner, target, refreshStats }: { owner: boolean; target: Target; refreshStats: () => void }) {
  const [picked, pick] = useState(target.id);
  const [query, type] = useState("");
  const [search, setSearch] = useState("");
  const [segment, setSegment] = useState(target.segment);
  const [language, setLanguage] = useState(target.language || "");
  const [cursor, setCursor] = useState<{before?: number; after?: number}>({});
  const listing = useRead<Page>(owner ? "/api/admin/directory" : search ? "/api/admin/users?q=" + encodeURIComponent(search) : "",
    owner ? JSON.stringify({ q: search, segment, language, ...cursor }) : undefined);
  const rows = listing.data;
  function show(id?: number) {
    pick(id);
    window.scrollTo(0, 0);
  }
  function change(q: string) {
    setSearch(q.trim());
    setCursor({});
  }
  function reset() {
    type(""); change(""); setLanguage(""); setSegment("all");
  }
  if (picked) return <Profile id={picked} owner={owner} back={() => show()}
    changed={() => { listing.refresh(); refreshStats(); }} />;
  return <>
    <form className="adm-search" onSubmit={event => {event.preventDefault(); change(query);}}>
      <MagnifyingGlassIcon size={20} />
      <input placeholder={owner ? "Имя, @ник, ID, почта или YP-" : "Точный @ник, ID, почта или YP-"} aria-label="Поиск людей" autoComplete="off" autoCapitalize="none" maxLength={255} value={query} onChange={event => type(event.target.value)} />
      {(query || search) && <button aria-label="Очистить поиск" type="button" onClick={() => {type(""); change("");}}><XIcon /></button>}
      <button type="submit" className="adm-submit" aria-label="Найти"><ArrowRightIcon size={20} weight="bold"/></button>
    </form>
    {owner && <>
      <div className="adm-filters">
        <select aria-label="Группа" value={segment} onChange={event => {setSegment(event.target.value); setCursor({});}}>
          {Object.entries(segments).map(([id, name]) => <option value={id} key={id}>{name}</option>)}
        </select>
        <select aria-label="Язык" value={language} onChange={event => {setLanguage(event.target.value); setCursor({});}}>
          <option value="">Все языки</option>
          {Object.entries(languages).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
        </select>
      </div>
      <div className="adm-picks">
        {["today", "named", "unnamed", "premium"].map(k => <button key={k} aria-pressed={segment === k}
          onClick={() => {setSegment(segment === k ? "all" : k); setCursor({});}}>{segments[k]}</button>)}
      </div>
    </>}
    {listing.state}
    {!owner && !search && <p className="adm-state">Для поиска введи точный идентификатор ученика.</p>}
    {rows && <>
      <div className="adm-spread adm-caption"><h2>{search ? "Найдено" : "Регистрации"} · {format(rows.total ?? rows.users.length)}</h2>
        {(search || segment !== "all" || language) && <button className="adm-link" onClick={reset}>Сбросить</button>}
      </div>
      {search && <p className="adm-muted break-words">Запрос «<bdi>{search}</bdi>»</p>}
      <div className="adm-list">
        {rows.users.map(p => <PersonRow key={p.id} person={p} onOpen={() => show(p.id)} />)}
        {!rows.users.length && <p className="adm-state">Совпадений нет. Попробуй изменить поиск или фильтр.</p>}
      </div>
      <div className="adm-spread">
        {Boolean(rows.after) && <button className="adm-link" onClick={() => {setCursor({after: rows.after}); window.scrollTo(0, 0);}}>← Новее</button>}
        {Boolean(rows.before) && <button className="adm-link ml-auto" onClick={() => {setCursor({before: rows.before}); window.scrollTo(0, 0);}}>Раньше →</button>}
      </div>
      <p className="adm-muted">Время регистрации по UTC. Ник обновляется при входе в Telegram-бот или приложение.</p>
    </>}
  </>;
}

function Copy({ label, value }: { label: string; value: string }) {
  const {notify} = useApp();
  async function copy() {
    try { await navigator.clipboard.writeText(value); notify("Скопировано"); }
    catch { notify("Выдели текст долгим нажатием и скопируй."); }
  }
  return <div className="adm-copy"><span>{label}</span><bdi>{value}</bdi><button aria-label={"Скопировать " + label} onClick={copy}><CopyIcon size={19}/></button></div>;
}

function Profile({id, owner, back, changed}: {id: number; owner: boolean; back: () => void; changed: () => void}) {
  const profile = useRead<Card>("/api/admin/users/" + id);
  const p = profile.data;
  return <>
    <button className="adm-link" onClick={back}><ArrowLeftIcon /> К списку</button>
    {profile.state}
    {p && <>
      <header className="adm-profile">
        <Avatar person={p}/><div><h2><bdi>{p.name || "Без имени"}</bdi></h2>
        <span><bdi>{who(p)}</bdi>{p.premium && <b>Premium</b>}</span></div>
      </header>
      <div className="adm-list">
        {p.username && <Copy label="Ник" value={"@" + p.username}/>}
        {p.telegram_id && <Copy label="Telegram ID" value={String(p.telegram_id)}/>}
        <Copy label="Аккаунт" value={p.public_id || String(id)}/>
        {p.email && <Copy label="Почта" value={p.email}/>}
      </div>
      <Pairs items={[["Внутренний ID", id], ["Регистрация · UTC", stamp(p.created_at)], ["Занятие · UTC", stamp(p.last_study_at)],
        ["Источник", p.source_label || "—"], ["Профиль", p.onboarded ? "Заполнен" : "Не завершён"],
        ["Premium", p.premium_until ? (p.premium ? "До " : "Истёк ") + stamp(p.premium_until).slice(0,10) : "Нет"]]}/>
      <section>
        <h2>Учёба</h2>
        <div className="adm-summary">
          <div><small>Уровень игры</small><strong>{p.level}</strong></div>
          <div><small>Опыт</small><strong>{format(p.xp)} XP</strong></div>
          <div><small>Серия</small><strong>{p.streak} дн.</strong></div>
        </div>
        {owner && p.lessons_completed !== undefined && <>
          <Pairs items={[
            ["Язык", languages[p.language] || p.language || "Не выбран"],
            ["Старт", levels[p.placement_level || ""] || p.placement_level || "—"], ["CEFR", p.cefr || "—"],
            ["Цель в день", p.daily_goal + " мин"], ["Пройдено уроков", p.lessons_completed],
            ["Ошибки в уроках", p.lesson_mistakes!], ["Фраз на повторение", p.review_phrases!],
            ["Карточек в словаре", p.words!], ["Достижения", p.achievements!], ["Монеты", format(p.coins!)],
            ["Запросы в чате", p.chats!], ["Реплики в звонках", p.call_turns!],
            ["Согласие на голос", p.voice_enabled ? "Есть" : "Нет"], ["Напоминания", p.reminders_on ? "Включены" : "Выключены"]
          ]}/>
          {!!p.recent_lessons?.length && <><h2>Последние уроки</h2>
            <div className="adm-list">{p.recent_lessons.map(item =>
              <div className="adm-entry" key={item.title + item.completed_at}><strong>{item.title}</strong>
                <small>{stamp(item.completed_at)} · {item.xp} XP · ошибок {item.mistakes}</small></div>)}</div>
          </>}
        </>}
      </section>
      <section>
        <h2>Покупки</h2>
        {p.paid_count !== undefined && <Pairs items={[["Оплачено", p.paid_count], ["Сумма", p.paid_rub + " ₽ · " + p.paid_stars + " Stars"]]}/>}
        {!!p.invalid_payments && <p role="alert">Требуют сверки · {p.invalid_payments}</p>}
        {p.payments.length ? <details><summary>Последние заказы · {p.payments.length}</summary>
          {p.payments.map((row, i) => <div key={i} className="adm-entry">{paymentName(row)} · {amount(row)}<small>{stamp(row.created_at)} UTC</small></div>)}
        </details> : <p className="adm-muted">Заказов пока нет</p>}
      </section>
      {owner && <Actions person={p} granted={() => {changed(); profile.refresh();}} removed={() => {changed(); back();}}/>}
    </>}
  </>;
}

function Actions({person, granted, removed}: {person: Person; granted: () => void; removed: () => void}) {
  const { notify } = useApp();
  const [days, setDays] = useState("30");
  const [code, setCode] = useState("");
  const [confirm, set] = useState<"grant" | "delete" | null>(null);
  const [busy, lock] = useState(false);
  async function apply() {
    if (busy || !confirm) return;
    lock(true);
    try {
      const url = "/api/admin/users/" + person.id;
      if (confirm === "grant") {
        await api(url + "/premium", {method: "POST", body: JSON.stringify({days: Number(days)})});
        notify("Premium продлён"); granted();
      } else {
        await api(url, {method: "DELETE"});
        notify("Аккаунт удалён"); removed();
      }
    } catch (e) { notify((e as Error).message); }
    finally { lock(false); set(null); }
  }
  return <section>
    <h2>Управление</h2>
    {!confirm ? <>
      <div className="flex gap-2">
        <input aria-label="Дней Premium" className="admin-field w-24" value={days} onChange={e => setDays(e.target.value)} type="number" min={1} max={3650}/>
        <button className="admin-btn flex-1" disabled={!Number.isInteger(+days) || +days < 1 || +days > 3650} onClick={() => set("grant")}>Выдать дни Premium</button>
      </div>
      <button className="adm-link adm-danger" onClick={() => {setCode(""); set("delete");}}>Удалить аккаунт</button>
    </> : <div className="grid gap-3">
      <strong>{confirm === "grant" ? "Добавить " + days + " дн. Premium" : "Навсегда удалить аккаунт"} · {person.public_id || person.id}?</strong>
      {confirm === "delete" && <label>Для подтверждения введи код аккаунта
        <input className="admin-field w-full" autoComplete="off" placeholder={person.public_id || String(person.id)} value={code} onChange={e => setCode(e.target.value)}/>
      </label>}
      <div className="flex gap-2"><button className="admin-choice" disabled={busy} onClick={() => set(null)}>Отмена</button>
        <button className="admin-btn flex-1" disabled={busy || (confirm === "delete" && code !== (person.public_id || String(person.id)))}
          onClick={apply}>{busy ? "Сохраняем…" : confirm === "delete" ? "Удалить" : "Подтвердить"}</button></div>
    </div>}
  </section>;
}
