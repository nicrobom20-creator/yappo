import { useEffect, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api, followCheckout, telegramCheckout } from "../api";
import { Star } from "./icons";
import { GoldButton } from "./World";
import { botLink } from "../lib/premium";
import {
  CARD_SBP_HINT,
  createStarsInvoice,
  fetchStarsPrices,
  starsSavingPercent,
  type StarsPlan,
  type StarsPrices,
} from "../lib/stars";
import { useApp } from "../state";
import type { User } from "../types";
import { ConsentLine } from "../screens/LegalScreen";

export type StarsPricesState = "loading" | "ready" | "error";


export function useStarsPrices() {
  const [starsPrices, setStarsPrices] = useState<StarsPrices | null>(null);
  const [starsPricesState, setStarsPricesState] = useState<StarsPricesState>("loading");

  useEffect(() => {
    if (!telegramCheckout()) return;
    let stopped = false;
    fetchStarsPrices()
      .then((prices) => {
        if (stopped) return;
        setStarsPrices(prices);
        setStarsPricesState("ready");
      })
      .catch(() => {
        if (stopped) return;
        setStarsPrices(null);
        setStarsPricesState("error");
      });
    return () => {
      stopped = true;
    };
  }, []);

  return { starsPrices, starsPricesState };
}


export function useStarsCheckout(plan: StarsPlan, onPremium?: () => void) {
  const navigate = useNavigate();
  const { notify, setUser } = useApp();
  const [busy, setBusy] = useState(false);
  const [starsNote, setStarsNote] = useState("");
  const creatingBill = useRef(false);
  const onPremiumRef = useRef(onPremium);
  onPremiumRef.current = onPremium;

  function opened(user: User | null | undefined) {
    if (user?.premium) onPremiumRef.current?.();
  }

  async function pay() {
    if (busy || creatingBill.current) return;
    creatingBill.current = true;
    setBusy(true);
    try {
      const message = await followCheckout(plan, navigate);
      if (message) notify(message);
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "Платёж не создан");
    } finally {
      creatingBill.current = false;
      setBusy(false);
    }
  }

  async function pollPremium() {
    for (let attempt = 0; attempt < 6; attempt += 1) {
      await new Promise((resolve) => window.setTimeout(resolve, 2000));
      try {
        const me = await api<User>("/api/me");
        setUser(me);
        if (me.premium) {
          opened(me);
          return true;
        }
      } catch {
        // keep polling
      }
    }
    return false;
  }

  async function payStars() {
    const openInvoice = window.Telegram?.WebApp?.openInvoice;
    if (!openInvoice) {
      notify("Оплата звёздами доступна в приложении Telegram.");
      return;
    }
    setBusy(true);
    setStarsNote("");
    try {
      const { invoice_link } = await createStarsInvoice(plan);
      openInvoice(invoice_link, (status) => {
        void (async () => {
          if (status === "cancelled" || status === "failed") {
            setStarsNote("");
            setBusy(false);
            return;
          }
          setStarsNote("Проверяем оплату…");
          try {
            const me = await api<User>("/api/me");
            setUser(me);
            if (me.premium) opened(me);
            else await pollPremium();
          } catch {
            await pollPremium();
          }
          setStarsNote("");
          setBusy(false);
        })();
      });
    } catch (reason) {
      notify(reason instanceof Error ? reason.message : "Не удалось открыть счёт в Stars");
      setBusy(false);
    }
  }

  return { busy, starsNote, checking: Boolean(starsNote), pay, payStars };
}

export function StarsAmount({ state, value }: { state: StarsPricesState; value?: number }) {
  if (state === "loading") return <span className="stars-skeleton" aria-hidden />;
  if (state !== "ready" || value == null || !Number.isFinite(value)) return null;
  return (
    <span className="whitespace-nowrap">
      {value} <Star size="0.8em" weight="fill" className="inline align-[-0.05em] text-sun-d" aria-label="звёзд" />
    </span>
  );
}

export function PlanTile({
  active,
  title,
  price,
  note,
  sub,
  badge,
  onClick,
}: {
  active: boolean;
  title: string;
  price: ReactNode;
  note: string;
  sub?: string;
  badge?: string;
  onClick: () => void;
}) {
  return (
    <button type="button" onClick={onClick} aria-pressed={active} className={`pay-tile ${active ? "pay-tile-on" : ""}`}>
      {badge && <span className="pay-tile-badge">{badge}</span>}
      <div className="pay-tile-name">{title}</div>
      <div className="pay-tile-price">{price}</div>
      <div className="pay-tile-note">{note}</div>
      {sub && <div className="pay-tile-sub">{sub}</div>}
    </button>
  );
}


export function StarsPlanTiles({
  plan,
  onPlan,
  starsPrices,
  starsPricesState,
}: {
  plan: StarsPlan;
  onPlan: (plan: StarsPlan) => void;
  starsPrices: StarsPrices | null;
  starsPricesState: StarsPricesState;
}) {
  const { config } = useApp();
  const telegram = telegramCheckout();
  const saving = telegram ? starsSavingPercent(starsPrices?.month, starsPrices?.year)
    : starsSavingPercent(Number(config?.prices.month), Number(config?.prices.year));
  const yearMonths = starsPrices?.month && starsPrices?.year
    ? Math.round(starsPrices.year / starsPrices.month)
    : 0;
  return (
    <div className="pay-tiles">
      <PlanTile
        active={plan === "month"}
        title="Месяц"
        price={telegram ? <StarsAmount state={starsPricesState} value={starsPrices?.month} /> : rubPrice(config?.prices.month) + " ₽"}
        note={telegram ? "автопродление в Stars, отмена в любой момент" : "разовая оплата, без автопродления"}
        sub={telegram ? "подписка · Stars" : "30 дней"}
        onClick={() => onPlan("month")}
      />
      <PlanTile
        active={plan === "year"}
        title="Год"
        price={telegram ? <StarsAmount state={starsPricesState} value={starsPrices?.year} /> : rubPrice(config?.prices.year) + " ₽"}
        note={"разовая оплата, без автопродления"}
        sub={!telegram ? "365 дней" : yearMonths > 0 ? `Как ${yearMonths} месяцев вместо 12` : undefined}
        badge={saving > 0 ? `Выгоднее на ${saving}%` : undefined}
        onClick={() => onPlan("year")}
      />
    </div>
  );
}

export function rubPrice(value?: string) {
  if (!value) return "—";
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? number.toLocaleString("ru-RU", { maximumFractionDigits: 2 }) : "—";
}

export function RollyPayOption({ plan, busy, onPay }: { plan: StarsPlan; busy: boolean; onPay: () => void }) {
  const { config, user } = useApp();
  if (!telegramCheckout() || !config?.rollypay_enabled || !user || user.is_guest) return null;
  const price = rubPrice(config.prices[plan]);
  return <>
    <button type="button" className="nw-ghost" disabled={busy || price === "—"} onClick={onPay}>
      СБП или карта · {price} ₽
    </button>
    <p className="fine">{CARD_SBP_HINT}</p>
  </>;
}


export function GuestCheckout() {
  const navigate = useNavigate();
  return (
    <div className="mt-4">
      <p className="fine">Для оплаты нужен постоянный аккаунт. Прогресс демо останется отдельно.</p>
      <button className="nw-ghost" type="button" onClick={() => navigate((window.location.pathname === "/gift" ? "/gift" : "/premium") + "?signin=1")}>Войти или зарегистрироваться</button>
    </div>
  );
}

export function StarsPayActions({
  plan,
  busy,
  checking,
  onStars,
  onCard,
  botUsername,
}: {
  plan: StarsPlan;
  busy: boolean;
  checking: boolean;
  onStars: () => void;
  onCard: () => void;
  botUsername?: string;
}) {
  const { config, user } = useApp();
  const telegram = telegramCheckout();
  if (!telegram && user?.is_guest) return <GuestCheckout />;
  const amount = rubPrice(config?.prices[plan]);
  return (
    <>
      <RollyPayOption plan={plan} busy={busy} onPay={onCard} />
      <div className="mt-3">
        <GoldButton onClick={telegram ? onStars : onCard} disabled={busy || (!telegram && amount === "—")}>
          {telegram ? (checking ? "Проверяем оплату…" : <><Star size={18} weight="fill" /> Оплатить звёздами</>)
            : busy ? "Открываем кассу…" : "Оплатить по СБП · " + amount + " ₽"}
        </GoldButton>
      </div>
      {!telegram && <p className="mt-2 text-center text-xs text-cream/75">{CARD_SBP_HINT}</p>}
      <ConsentLine />
      <p className="mt-2 text-center text-[11px] text-cream/80">
        <button type="button" className="underline" onClick={() => openBotCommand(botUsername ?? config?.bot_username, "terms")}>Условия</button>
        {" · "}
        <button type="button" className="underline" onClick={() => openBotCommand(botUsername ?? config?.bot_username, "paysupport")}>Поддержка оплаты</button>
      </p>
    </>
  );
}

export function openBotCommand(username: string | undefined, command: string) {
  const url = `${botLink(username)}?start=${command}`;
  const webApp = window.Telegram?.WebApp;
  if (webApp?.openTelegramLink) {
    webApp.openTelegramLink(url);
    return;
  }
  if (webApp?.openLink) {
    webApp.openLink(url);
    return;
  }
  window.open(url, "_blank", "noopener");
}
