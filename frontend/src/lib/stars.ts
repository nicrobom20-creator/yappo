import { api } from "../api";

/** Draft Stars billing API (backend may not be live yet). Keep paths in one place. */
export const STARS_PRICES_PATH = "/api/payments/stars/prices";
export const STARS_INVOICE_PATH = "/api/payments/stars/invoice";

/** Muted hint under the card/SBP link. Remove this constant to drop the line. */
export const CARD_SBP_HINT = "💡 Удобнее всего оплатить по СБП: быстро и без комиссии Telegram";

export type StarsPlan = "month" | "year";

export interface StarsPrices {
  month: number;
  year: number;
}

export function fetchStarsPrices() {
  return api<StarsPrices>(STARS_PRICES_PATH);
}

export function createStarsInvoice(plan: StarsPlan) {
  return api<{ invoice_link: string }>(STARS_INVOICE_PATH, {
    method: "POST",
    body: JSON.stringify({ plan }),
  });
}

export function starsSavingPercent(month?: number, year?: number): number {
  if (!month || !year || month * 12 <= year) return 0;
  return Math.round((1 - year / (month * 12)) * 100);
}
