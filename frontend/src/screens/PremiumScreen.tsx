import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, syncBilling, telegramCheckout } from "../api";
import { premiumStatusLine } from "../lib/premium";
import { GuestCheckout, RollyPayOption, rubPrice, useStarsCheckout } from "../components/StarsCheckout";
import { usePaymentReturn } from "../components/PaymentReturn";
import { CARD_SBP_HINT, starsSavingPercent, type StarsPlan } from "../lib/stars";
import { useApp } from "../state";
import { openLegal } from "./LegalScreen";

export function PremiumScreen() {
  const { config, user, setUser, notify } = useApp();
  const navigate = useNavigate();
  const [plan, setPlan] = useState<StarsPlan>("year");
  const { busy, starsNote, checking, pay, payStars } = useStarsCheckout(plan);
  const { notice, locked } = usePaymentReturn();
  const telegram = telegramCheckout();
  const prices = telegram ? config?.stars : config?.prices;
  const price = (key: StarsPlan) => telegram
    ? (config?.stars?.[key] || "—") + " Stars" : rubPrice(config?.prices[key]) + " ₽";
  const pct = starsSavingPercent(Number(prices?.month), Number(prices?.year));
  const trialOk = Boolean(user && !user.premium && !user.trial_used && user.has_telegram && !user.is_guest);

  async function startTrial() {
    try {
      await api("/api/trial", { method: "POST" });
      const next = await syncBilling();
      if (next.user) setUser(next.user);
      notify("Три дня Premium открыты. Списаний не будет.");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Пробный период не открылся");
    }
  }

  async function restore() {
    try {
      const next = await syncBilling();
      if (next.user) setUser(next.user);
      notify(next.user?.premium ? "Premium на месте." : "Активной покупки не нашли.");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Не удалось проверить покупки");
    }
  }

  return (
    <div className="paywall">
      <button type="button" className="nw-icon" onClick={() => navigate(-1)} aria-label="Закрыть">×</button>
      <img className="hero" src="/mascots/parrot-celebrate.webp" alt="" />
      <div className="kicker">YAPPO PREMIUM</div>
      <h1>Говори без лимитов</h1>
      {notice}
      {starsNote && <p role="status">{starsNote}</p>}
      {user?.premium && <p>{premiumStatusLine(user)} <button type="button" className="nw-ghost" onClick={() => navigate("/subscription")}>Подписка</button></p>}
      <div className="benefit"><span>✓</span><div><b>Безлимитные уроки и разговор</b><span>вместо 3 уроков и 5 сообщений в день</span></div></div>
      <div className="benefit"><span>✓</span><div><b>Диалог-квесты и все города</b><span>Париж, Рим, Берлин и другие</span></div></div>
      <div className="benefit"><span>✓</span><div><b>Щит серии и редкие наряды Яппо</b></div></div>
      <div className="plans">
        <button type="button" className={`plan-card ${plan === "month" ? "is-on" : ""}`} onClick={() => setPlan("month")}>
          <div>Месяц</div>
          <b>{price("month")}</b>
          <div className="fine">30 дней</div>
          <div className="fine">{telegram ? "Автопродление в Stars" : "Разовый платёж"}</div>
        </button>
        <button type="button" className={`plan-card ${plan === "year" ? "is-on" : ""}`} onClick={() => setPlan("year")}>
          {pct > 0 && <span className="badge">−{pct}%</span>}
          <div>Год</div>
          <b>{price("year")}</b>
          <div className="fine">365 дней</div>
          <div className="fine">Разовый платёж</div>
        </button>
      </div>
      {!locked && <RollyPayOption plan={plan} busy={busy} onPay={() => void pay()} />}
      {!telegram && user?.is_guest ? <GuestCheckout /> : !locked && (
        <button type="button" className="nw-gold" disabled={busy || !(Number(prices?.[plan]) > 0)} onClick={() => void (telegram ? payStars() : pay())}>
          {checking ? "Проверяем оплату…" : busy ? "Открываем счёт…" : telegram ? "Оплатить · " + price(plan) : "Оплатить по СБП · " + price(plan)}
        </button>
      )}
      <p className="fine">{telegram ? (plan === "month"
        ? "Telegram Stars. Продление каждые 30 дней. Отменить можно в разделе «Подписка»."
        : "Telegram Stars. Разовый платёж без автопродления.") : CARD_SBP_HINT}</p>
      {trialOk && !locked && (
        <button type="button" className="nw-ghost" disabled={busy} onClick={() => void startTrial()}>Попробовать 3 дня бесплатно</button>
      )}
      <p className="fine">
        <button type="button" onClick={() => openLegal("/terms")}>Условия</button>
        {" · "}
        <button type="button" onClick={() => openLegal("/privacy")}>Конфиденциальность</button>
        {" · "}
        <button type="button" onClick={() => void restore()}>Восстановить покупки</button>
      </p>
    </div>
  );
}
