import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, readInitData, syncBilling } from "../api";
import { Atmosphere } from "../components/World";
import { botLink, premiumStatusLine } from "../lib/premium";
import { useStarsCheckout } from "../components/StarsCheckout";
import type { StarsPlan } from "../lib/stars";
import { useApp } from "../state";
import { openLegal } from "./LegalScreen";

type PayState = "idle" | "waiting" | "paid" | "failed";

const COPY: Record<Exclude<PayState, "idle">, string> = {
  waiting: "Ожидаем оплату",
  paid: "Оплачено",
  failed: "Не прошло",
};

export function PremiumScreen() {
  const { config, user, setUser, notify } = useApp();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const paidFlag = params.get("paid");
  const [plan, setPlan] = useState<StarsPlan>("year");
  const [payState, setPayState] = useState<PayState>(paidFlag === "1" ? "waiting" : paidFlag === "0" ? "failed" : "idle");
  const [payNote, setPayNote] = useState("");
  const { busy, starsNote, checking, pay, payStars } = useStarsCheckout(plan);
  const outside = (paidFlag === "1" || paidFlag === "0") && !readInitData();

  useEffect(() => {
    if (outside || (paidFlag !== "1" && paidFlag !== "0")) return;
    let stopped = false;
    let timer = 0;
    let tries = 0;

    async function tick() {
      try {
        const result = await syncBilling();
        if (stopped) return;
        if (result.user) setUser(result.user);
        if (result.state === "paid") {
          setPayState("paid");
          setPayNote("Premium открыт.");
          return;
        }
        if (result.state === "failed") {
          setPayState("failed");
          setPayNote("Деньги не списались. Можно попробовать ещё раз.");
          return;
        }
        setPayState(paidFlag === "0" ? "failed" : "waiting");
        setPayNote(paidFlag === "0"
          ? "Если деньги всё же списались, мы проверим ещё раз в течение получаса."
          : "Банк ещё не подтвердил. Проверяем сами, страница обновится.");
      } catch {
        if (stopped) return;
        setPayNote("Не удалось спросить банк. Проверим ещё раз.");
      }
      tries += 1;
      if (!stopped && tries < 20) timer = window.setTimeout(tick, 3000);
    }

    void tick();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
  }, [paidFlag, outside, setUser]);

  if (outside) {
    const back = botLink(config?.bot_username);
    return (
      <Atmosphere language={user?.language || "world"} padNav={false}>
        <div className="min-h-dvh px-4 pb-8 pt-[max(18px,env(safe-area-inset-top))]">
          <div className="mt-10 flat-kicker">Yappo Premium</div>
          <h1 className="mt-3 max-w-sm font-display text-4xl font-extrabold leading-tight">
            {paidFlag === "1" ? "Оплата получена, вернитесь в бот" : "Вернитесь в бот"}
          </h1>
          <p className="mt-3 max-w-sm text-sm text-cream/75">
            {paidFlag === "1"
              ? "Доступ откроется в Telegram, на том аккаунте, с которого вы оплачивали."
              : "Если деньги всё же списались, откройте бота — мы проверим счёт там."}
          </p>
          <a className="flat-btn mt-6 h-12" href={back}>Вернуться в бот</a>
        </div>
      </Atmosphere>
    );
  }

  const monthRub = Math.round(Number(config?.prices.month) || 199);
  const yearRub = Math.round(Number(config?.prices.year) || 1999);
  const save = Math.max(0, monthRub * 12 - yearRub);
  const pct = monthRub * 12 > yearRub ? Math.round((1 - yearRub / (monthRub * 12)) * 100) : 0;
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
      {payState !== "idle" && <p role="status">{COPY[payState]}. {payNote}</p>}
      {starsNote && <p role="status">{starsNote}</p>}
      {user?.premium && <p>{premiumStatusLine(user)} <button type="button" className="nw-ghost" onClick={() => navigate("/subscription")}>Подписка</button></p>}
      <div className="benefit"><span>✓</span><div><b>Безлимитные уроки и разговор</b><span>вместо 3 уроков и 5 сообщений в день</span></div></div>
      <div className="benefit"><span>✓</span><div><b>Диалог-квесты и все города</b><span>Париж, Рим, Берлин и другие</span></div></div>
      <div className="benefit"><span>✓</span><div><b>Щит серии и редкие наряды Яппо</b></div></div>
      <div className="plans">
        <button type="button" className={`plan-card ${plan === "month" ? "is-on" : ""}`} onClick={() => setPlan("month")}>
          <div>Месяц</div>
          <b>{monthRub} ₽</b>
          <div className="fine">в месяц</div>
          <div className="fine">Продлевается сам</div>
        </button>
        <button type="button" className={`plan-card ${plan === "year" ? "is-on" : ""}`} onClick={() => setPlan("year")}>
          {pct > 0 && <span className="badge">−{pct}%</span>}
          <div>Год</div>
          <b>{yearRub.toLocaleString("ru-RU")} ₽</b>
          <div className="fine">{Math.round(yearRub / 12)} ₽ в месяц</div>
          <div className="fine">Разовый платёж</div>
        </button>
      </div>
      {trialOk && (
        <button type="button" className="nw-gold" onClick={() => void startTrial()}>Попробовать 3 дня бесплатно</button>
      )}
      <button type="button" className={trialOk ? "nw-ghost" : "nw-gold"} disabled={busy} onClick={() => void payStars()}>{checking ? "Проверяем оплату…" : "Оплатить звёздами"}</button>
      <button type="button" className="nw-ghost" disabled={busy} onClick={() => void pay()}>Карта или СБП · {plan === "year" ? yearRub.toLocaleString("ru-RU") : monthRub} ₽</button>
      <p className="fine">Оплата Telegram Stars. Месячная подписка продлевается каждые 30 дней, отменить можно в любой момент в приложении — доступ сохранится до конца оплаченного срока. {save > 0 ? `Год выгоднее на ${save} ₽.` : ""}</p>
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
