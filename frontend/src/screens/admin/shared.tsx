import { useEffect, useState } from "react";
import { CaretRightIcon } from "@phosphor-icons/react/dist/csr/CaretRight";
import { CrownSimpleIcon } from "@phosphor-icons/react/dist/csr/CrownSimple";
import { api } from "../../api";

export type Person = {
  id: number; public_id: string; name: string; telegram_id: number | null;
  username: string; account: "telegram" | "email" | "guest"; language: string;
  last_study_at: string | null; created_at: string; xp: number; level: number;
  streak: number; onboarded: boolean; premium: boolean; premium_until: string | null;
};
export type Page = { users: Person[]; total: number; before: number; after: number };
export type OpenPeople = (segment: string, id?: number, language?: string) => void;
export type Stats = {
  users: number; new_today: number; new_7d: number; dau: number; wau: number; mau: number;
  stars_received: number; invalid_payments: number; completed_lessons: number;
  as_of: string; onboarded: number; telegram: number; with_username: number;
  languages: Record<string, number>; first_lesson_users: number;
  pilot: { opened: number; first: number; finished: number; daily: number; passed: number };
  first_lesson_percent: number | null;
  campaigns: { source: string; label: string; registered: number; onboarded: number; learned: number }[];
  retention: Record<string, { cohort: number; returned: number; percent: number | null }>;
  premium: number; revenue_rub: number;
};
export type Payment = {
  amount: string; status: string; currency: string; plan: string; created_at: string; test: boolean;
};

export const languages: Record<string, string> = {
  en: "Английский", de: "Немецкий", zh: "Китайский", es: "Испанский", fr: "Французский", it: "Итальянский",
};
export const format = (n: number) => n.toLocaleString("ru-RU");
export const stamp = (s?: string | null) => s ? s.slice(0, 10).split("-").reverse().join(".") + " · " + s.slice(11, 16) : "—";
export const who = (p: Person) => p.username ? "@" + p.username : p.telegram_id ? "Без @ника" : p.account === "email" ? "Только почта" : "Гость";
export const paymentName = (p: Payment) => {
  const plan: Record<string, string> = { year: "Год", month: "Месяц", gift: "Подарок" };
  const status: Record<string, string> = { paid: "Оплачен", pending: "Ожидает", failed: "Ошибка", refunded: "Возврат", canceled: "Отменён", expired: "Истёк", chargeback: "Оспорен" };
  return [plan[p.plan] || p.plan, status[p.status] || p.status, p.test && "Тест"].filter(Boolean).join(" · ");
};
export const amount = (p: Payment) => p.amount + " " + (p.currency === "XTR" ? "Stars" : p.currency === "RUB" ? "₽" : p.currency);

// Do not show the previous account's data while switching users or search filters.
export function useRead<T>(url: string, body?: string) {
  const [revision, retry] = useState(0);
  const key = JSON.stringify([url, body, revision]);
  const [result, set] = useState<{ key: string; data?: T; error?: string }>();
  useEffect(() => {
    if (!url) return;
    const c = new AbortController();
    api<T>(url, { method: body ? "POST" : "GET", body, signal: c.signal })
      .then(data => { if (!c.signal.aborted) set({key, data}); })
      .catch(e => { if (!c.signal.aborted) set({key, error: e.message || "Не удалось загрузить"}); });
    return () => c.abort();
  }, [key, url, body]);
  const active = result?.key === key ? result : null;
  const refresh = () => retry(n => n + 1);
  const state = !url || active?.data ? null : active?.error
    ? <div className="adm-state" role="alert">{active.error}<button className="adm-link" onClick={refresh}>Повторить</button></div>
    : <p className="adm-state" role="status">Загружаем…</p>;
  return { data: active?.data, state, refresh };
}

export function Avatar({ person }: { person: Person }) {
  const letter = Array.from(person.name.trim() || person.username || "Я")[0];
  return <span aria-hidden className={"adm-avatar tone-" + (person.id % 5)}>{letter.toUpperCase()}</span>;
}

export function PersonRow({ person: p, onOpen }: { person: Person; onOpen: () => void }) {
  return <button className="adm-person" onClick={onOpen}>
    <Avatar person={p} />
    <span className="adm-identity">
      <strong><bdi>{p.name || p.public_id || "Без имени"}</bdi>{p.premium && <CrownSimpleIcon size={16} weight="fill" aria-label="Premium" />}</strong>
      <small><bdi>{who(p)}</bdi>{!p.username && p.telegram_id ? " · " + p.telegram_id : ""}</small>
    </span>
    <span className="adm-when">{p.created_at.slice(8, 10)}.{p.created_at.slice(5, 7)}<small>{p.created_at.slice(11, 16)}</small></span>
    <CaretRightIcon size={16} />
  </button>;
}

export function Pairs({ items }: { items: [string, string | number][] }) {
  return <dl className="adm-pairs">{items.map(([name, value]) =>
    <div key={name}><dt>{name}</dt><dd><bdi>{value}</bdi></dd></div>)}</dl>;
}
