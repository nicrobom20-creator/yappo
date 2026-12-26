import { ApiError } from "../api";

export const TOKEN = "yappo_partner_token";
// A Telegram WebView may share origin storage with other accounts. Keep the
// current Mini App login in this window only, separate from browser sessions.
export const miniInit = window.Telegram?.WebApp?.initData?.trim()
  || new URLSearchParams(location.hash.slice(1)).get("tgWebAppData") || "";
let miniToken = "";
export function partnerToken() {
  return miniInit ? miniToken : localStorage.getItem(TOKEN);
}
export function setPartnerToken(token = "") {
  if (miniInit) miniToken = token;
  else if (token) localStorage.setItem(TOKEN, token);
  else localStorage.removeItem(TOKEN);
}
export type Offer = {
  bot_username: string;
  partners_bot_username?: string;
  share: string;
  hold_days: number;
  min_payout: string;
  month_rub: string;
  year_rub: string;
  month_share: string;
  year_share: string;
  csrf?: string;
  smtp?: boolean;
};

export type LinkRow = { id: number; code: string; title: string; url: string; clicks: number; signups: number; purchases: number; earned: string };
export type MailDelivery = {
  need?: string;
  email_verification_required?: boolean;
  resend_after?: number;
};
export type Profile = MailDelivery & {
  status: string;
  channel?: string;
  channel_url?: string;
  promotion?: string;
  has_credentials?: boolean;
  email?: string;
  phone?: string;
  email_verified?: boolean;
  phone_verified?: boolean;
  smtp?: boolean;
  audience?: number;
  audience_tier?: string;
  tier?: string;
  rank?: { name: string; paying: number; next: number | null; left: number; badge: string; progress: number };
  notify_sales?: boolean;
  tg_linked?: boolean;
  frozen?: boolean;
  fraud_note?: string;
  payout_method?: string;
  payout_mask?: string;
  balances?: { available: string; held: string; paid: string; reserved?: string; debt: string; next_hold_label: string };
  links?: LinkRow[];
  offer?: Offer;
};
export type Dash = Profile & {
  funnel?: { clicks: number; signups: number; signup_rate: number; purchases: number; purchase_rate: number; click_to_purchase: number };
  earned_period?: string;
  earned_delta?: number | null;
  series?: { day: string; amount: string }[];
  period?: { start: string; end: string };
};
export type Payout = { id: number; amount: string; method: string; mask: string; status: string; created_at: string; paid_at: string };
export type PromoItem = {
  id: number; code: string; tier: string; uses: number; activations: number; paying_users: number; revenue: string;
  active: boolean; reward: { coins: number; wardrobe: string[]; premium_days: number; mascot: string };
};
export type PromoBox = { tier: string; limit: number; active: number; items: PromoItem[] };
export type Analytics = {
  days: number;
  series: { day: string; clicks: number; starts: number; revenue: string }[];
  funnel: { clicks: number; starts: number; payments: number; click_to_start: number; start_to_pay: number; click_to_pay: number };
  epc: string;
  earned: string;
  comparison: { kind: string; id: number; title: string; code: string; clicks: number; starts: number; payments: number; conversion: number; revenue: string }[];
};

export function cookie(name: string) {
  const match = document.cookie.split("; ").find(item => item.startsWith(name + "="));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : "";
}

// /me, links and payouts are shared. Cookie-only routes must never operate
// on a second account when a Telegram session is in use.
export async function partnerApi<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  const token = partnerToken();
  const shared = /^\/api\/partners\/(me|apply|links|payouts|requisites|verify-email|resend)(\?|$)/.test(path);
  if (token && shared) headers.set("Authorization", "Bearer " + token);
  const form = /^\/api\/partners\/(login|register|password\/)/.test(path);
  const csrf = cookie(form ? "yappo_form" : "yappo_partner_csrf");
  const isolated = (token && shared) || path === "/api/partners/auth/telegram";
  if (!isolated && csrf && init.method && init.method !== "GET") headers.set("x-csrf-token", csrf);
  const response = await fetch(path, { ...init, headers, credentials: isolated ? "omit" : "same-origin" });
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) throw new ApiError(response.status, data?.detail ?? "Не удалось получить ответ от сервера");
  return data as T;
}

export function message(reason: unknown) {
  return reason instanceof ApiError ? reason.message : "Не удалось связаться с сервером. Проверьте соединение и повторите попытку.";
}

export function rub(value?: string | number) {
  if (value == null || value === "" || !Number.isFinite(Number(value))) return "—";
  return Number(value).toLocaleString("ru-RU", { maximumFractionDigits: 2 }) + " ₽";
}

export function percent(offer?: Offer | null) {
  return (Number(offer?.share ?? 0.5) * 100).toLocaleString("ru-RU", { maximumFractionDigits: 2 }) + "%";
}

export function shortDate(day: string) {
  return new Date(day).toLocaleDateString("ru-RU", { day: "numeric", month: "short", timeZone: "UTC" });
}
