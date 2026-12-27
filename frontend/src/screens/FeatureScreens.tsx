import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { usePaymentReturn } from "../components/PaymentReturn";
import { GuestCheckout, rubPrice } from "../components/StarsCheckout";
import { CARD_SBP_HINT, starsSavingPercent } from "../lib/stars";
import { api, followCheckout, telegramCheckout } from "../api";
import { cityPhrases, italianRome } from "../lib/cityPhrases";
import { cityName } from "../lib/world";
import { useApp } from "../state";
import type { User } from "../types";

function Back({ title }: { title: string }) {
  const navigate = useNavigate();
  return (
    <header className="screen-top">
      <button type="button" onClick={() => navigate(-1)} aria-label="Назад">←</button>
      <h1 className="screen-title">{title}</h1>
    </header>
  );
}

export { MistakesScreen } from "./MistakesScreen";

export function PostcardScreen() {
  const { city = "london" } = useParams();
  const { user } = useApp();
  const name = cityName(city);
  const local = city === "rome" && user?.language === "it" ? italianRome : cityPhrases[city];
  const art = `/art/${name === "Город" ? "world" : city}-720.webp`;
  const link = `https://t.me/YappoLang_Bot?startapp=ref_${user?.referral_code || ""}`;

  async function save() {
    const canvas = document.createElement("canvas");
    canvas.width = 720;
    canvas.height = 1180;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const image = new Image();
    image.src = art;
    try {
      await image.decode();
      ctx.drawImage(image, 0, 0, 720, 1180);
    } catch {
      ctx.fillStyle = "#1a1440";
      ctx.fillRect(0, 0, 720, 1180);
    }
    ctx.fillStyle = "rgba(8,10,34,.76)";
    ctx.fillRect(0, 0, 720, 220);
    ctx.fillRect(0, 900, 720, 280);
    ctx.fillStyle = "#fff";
    ctx.font = "800 64px Unbounded, sans-serif";
    ctx.fillText(name, 36, 120, 648);
    ctx.font = "700 28px Onest, sans-serif";
    ctx.fillText(local?.[2] || "Привет из Yappo", 36, 981, 648);
    if (local) ctx.fillText(local[3], 36, 1040, 648);
    ctx.fillStyle = "#ffda70";
    ctx.fillText("Yappo", 36, 1128, 648);
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob) return;
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `yappo-${city}.png`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  function story() {
    const webApp = window.Telegram?.WebApp;
    const media = new URL(art, window.location.origin).href;
    if (webApp?.shareToStory && window.location.protocol === "https:") {
      webApp.shareToStory(media, { text: `${name} · Я учу языки в Yappo.` });
      return;
    }
    void save();
  }

  function send() {
    const url = `https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent("Открытка из Yappo. Пойдём учить языки?")}`;
    const webApp = window.Telegram?.WebApp;
    if (webApp?.openTelegramLink) webApp.openTelegramLink(url);
    else window.open(url, "_blank", "noopener");
  }

  return (
    <div className="post-screen">
      <Back title="Открытка" />
      <div className="post-card">
        <img src={art} alt="" />
        <div className="top"><b style={{ fontFamily: "Unbounded, sans-serif", fontSize: 28 }}>{name}</b><div>Привет из Yappo</div></div>
        <div className="bot">
          <b>{local?.[2] || "Путешествие с Yappo"}</b>
          {local && <div>{local[3]}</div>}
        </div>
      </div>
      <button type="button" className="nw-go" onClick={story}>Поделиться в сторис</button>
      <div className="row-2">
        <button type="button" className="nw-ghost" onClick={send}>Отправить другу</button>
        <button type="button" className="nw-ghost" onClick={() => void save()}>Сохранить</button>
      </div>
      <p className="fine">За каждого друга, пришедшего по открытке, — крекеры и монеты.</p>
    </div>
  );
}

export function GiftScreen() {
  const { code = "" } = useParams();
  const { notify, setUser, config, user } = useApp();
  const navigate = useNavigate();
  const telegram = telegramCheckout();
  const payment = usePaymentReturn(true);
  const [starsLink, setLink] = useState("");
  const link = payment.link || starsLink;
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!code) return;
    api<{ user: User }>("/api/gifts/claim", { method: "POST", body: JSON.stringify({ code }) })
      .then((data) => {
        setUser(data.user);
        notify("Месяц Premium открыт. Можно заниматься.");
      })
      .catch((error: Error) => notify(error.message));
  }, [code, notify, setUser]);

  async function payStars() {
    const openInvoice = window.Telegram?.WebApp?.openInvoice;
    if (!openInvoice) {
      notify("Оплата звёздами открывается в Telegram.");
      return;
    }
    setBusy(true);
    try {
      const { invoice_link, order_id } = await api<{ invoice_link: string; order_id: string }>("/api/payments/stars/invoice", {
        method: "POST",
        body: JSON.stringify({ plan: "gift" }),
      });
      openInvoice(invoice_link, (status) => {
        void (async () => {
          try {
            if (status !== "paid" && status !== "pending") return;
            for (let i = 0; i < 6; i += 1) {
              const mine = await api<{ link: string }>("/api/gifts?order_id=" + encodeURIComponent(order_id));
              if (mine.link) {
                setLink(mine.link);
                return;
              }
              await new Promise((resolve) => window.setTimeout(resolve, 1500));
            }
            notify("Ждём подтверждения от Telegram. Не оплачивай повторно.");
          } catch {
            notify("Не удалось проверить платёж. Обратись в поддержку.");
          } finally {
            setBusy(false);
          }
        })();
      });
    } catch (error) {
      notify(error instanceof Error ? error.message : "Счёт не открылся");
      setBusy(false);
    }
  }

  async function payCard() {
    setBusy(true);
    try {
      const message = await followCheckout("gift", navigate);
      if (message) notify(message);
    } catch (error) {
      notify(error instanceof Error ? error.message : "Платёж не создан");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="gift-screen">
      <Back title="Подари Premium" />
      <img src="/mascots/parrot-celebrate.webp" alt="" style={{ width: 140, display: "block", margin: "12px auto" }} />
      <h2>Месяц Premium другу</h2>
      <p className="fine">Друг откроет ссылку и получит 30 дней. Тебе подписка от этого не продлевается.</p>
      {payment.notice}
      {code ? <p>Активируем подарок…</p> : null}
      {link ? (
        <p className="glass-card" style={{ marginTop: 12 }}>{link}</p>
      ) : !telegram && user?.is_guest && !code ? <GuestCheckout /> : !payment.locked && !code && (
        <>
          <button type="button" className="nw-gold" disabled={busy} onClick={() => void (telegram ? payStars() : payCard())}>
            {busy ? "Открываем счёт…" : telegram ? "Оплатить · " + (config?.stars?.month || "—") + " Stars"
              : "Оплатить по СБП · " + rubPrice(config?.prices.month) + " ₽"}
          </button>
          {!telegram && <p className="fine">{CARD_SBP_HINT}</p>}
          <p className="fine">Ссылка появится здесь после подтверждения оплаты.</p>
        </>
      )}
    </div>
  );
}

export function SubscriptionScreen() {
  const { user, config } = useApp();
  const navigate = useNavigate();
  const sub = user?.home?.subscription;
  const telegram = telegramCheckout();
  const prices = telegram ? config?.stars : config?.prices;
  const savings = starsSavingPercent(Number(prices?.month), Number(prices?.year));

  return (
    <div className="sub-screen">
      <Back title="Подписка" />
      <div className="glass-card" style={{ marginTop: 18 }}>
        <div className="screen-top">
          <div>
            <h2>Yappo Premium</h2>
            {sub?.plan && <p className="fine">{sub.plan === "year" ? "Годовая оплата" : "Месячная подписка"}</p>}
          </div>
          <b style={{ marginLeft: "auto", background: "#6bf5a0", color: "#04230f", borderRadius: 10, padding: "4px 8px" }}>{sub?.active ? "АКТИВНА" : "НЕТ"}</b>
        </div>
        {sub?.plan && <p>Стоимость <b style={{ float: "right" }}>{sub.price || "—"}</b></p>}
        <p>Следующее списание <b style={{ float: "right" }}>{sub?.active && sub.autorenew ? sub.until_label : "нет"}</b></p>
        <p>Автопродление <b style={{ float: "right" }}>{sub?.autorenew ? "Включено" : "Выключено"}</b></p>
        <p>Оплата <b style={{ float: "right" }}>{sub?.method || "—"}</b></p>
      </div>
      <p className="kicker">ВАМ ДОСТУПНО</p>
      <div className="glass-card" style={{ marginTop: 8 }}>
        <p>✓ Безлимитные уроки и разговор</p>
        <p>✓ Все города и диалог-квесты</p>
        <p>✓ Редкие наряды Яппо</p>
      </div>
      {sub?.can_upgrade && (
        <button type="button" className="nw-ghost" onClick={() => navigate("/premium")}>
          Перейти на год
          {prices?.year && <> — {telegram ? prices.year + " Stars" : rubPrice(config?.prices.year) + " ₽"}</>}
          {savings > 0 && <small style={{ color: "#6bf5a0" }}> выгода {savings}%</small>}
        </button>
      )}
      <p className="fine"><Link to="/terms">Условия</Link> · <Link to="/privacy">Конфиденциальность</Link> · <a href="https://t.me/vraelstudio">Поддержка</a></p>
    </div>
  );
}
