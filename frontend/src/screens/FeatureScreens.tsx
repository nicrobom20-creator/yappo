import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { usePaymentReturn } from "../components/PaymentReturn";
import { GuestCheckout, rubPrice } from "../components/StarsCheckout";
import { CARD_SBP_HINT } from "../lib/stars";
import { api, followCheckout, haptic, telegramCheckout } from "../api";
import { cityPhrases, italianRome } from "../lib/cityPhrases";
import { cityName } from "../lib/world";
import { useApp } from "../state";
import type { PetHome, User } from "../types";

function Back({ title }: { title: string }) {
  const navigate = useNavigate();
  return (
    <header className="screen-top">
      <button type="button" onClick={() => navigate(-1)} aria-label="Назад">←</button>
      <h1 className="screen-title">{title}</h1>
    </header>
  );
}

export function PetScreen() {
  const { user, setUser } = useApp();
  const navigate = useNavigate();
  const [pet, setPet] = useState<PetHome | null>(user?.home?.pet || null);
  const [note, setNote] = useState("");

  const [attempt, setAttempt] = useState(0);
  const [loading, setLoading] = useState(true);
  const [feeding, setFeeding] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setNote("");
    api<{ pet: PetHome; user: User }>("/api/pet").then((data) => {
      if (!active) return;
      setPet(data.pet);
      setUser(data.user);
    }).catch(() => {
      if (active) {
        setPet(null);
        setNote("Не удалось открыть дом. Проверь подключение.");
      }
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [setUser, attempt]);

  async function feed() {
    if (feeding || loading) return;
    setFeeding(true);
    setNote("");
    try {
      const data = await api<{ pet: PetHome; user: User }>("/api/pet/feed", { method: "POST" });
      setPet(data.pet);
      setUser(data.user);
      haptic("success");
    } catch (error) {
      setNote(error instanceof Error ? error.message : "Не получилось покормить");
    } finally {
      setFeeding(false);
    }
  }

  if (!pet) return (
    <div className="pet-screen">
      <Back title="Дом Яппо" />
      <p role="status">{loading ? "Открываем дом…" : note || "Дом пока недоступен."}</p>
      {!loading && <button type="button" className="nw-go" onClick={() => setAttempt(value => value + 1)}>Ещё раз</button>}
    </div>
  );
  const stages = [
    ["egg", "Яйцо"],
    ["chick", "Птенец"],
    ["teen", "Подросток"],
    ["captain", "Капитан"],
  ] as const;
  return (
    <div className="pet-screen">
      <Back title="Дом Яппо" />
      <span className="nw-pill" style={{ float: "right" }}>★ {user?.coins || 0}</span>
      <img src="/mascots/parrot-idle.webp" alt="" style={{ width: 120, display: "block", margin: "80px auto 0" }} />
      <p className="nw-bubble" style={{ position: "relative", top: 0, right: 0, width: "auto" }}>{pet.line}</p>
      <div className="glass-card" style={{ marginTop: 16 }}>
        <div className="bars">
          <label>Радость <b style={{ color: "#ff7aa0" }}>{pet.joy}%</b><div className="bar"><i style={{ width: `${pet.joy}%`, background: "#ff7aa0" }} /></div></label>
          <label>Сытость <b style={{ color: "#ffc94a" }}>{pet.full}%</b><div className="bar"><i style={{ width: `${pet.full}%`, background: "#ffc94a" }} /></div></label>
          <label>Энергия <b style={{ color: "#6bf5a0" }}>{pet.energy}%</b><div className="bar"><i style={{ width: `${pet.energy}%`, background: "#6bf5a0" }} /></div></label>
        </div>
        <p>Дружба · уровень {pet.friendship} {pet.next_title ? `· до «${pet.next_title}» ещё ${pet.days_to_next} дн.` : ""}</p>
      </div>
      <h2>Как растёт Яппо</h2>
      <div className="evo">
        {stages.map(([code, label]) => (
          <div key={code} className={pet.code === code ? "age-choice is-on" : ""}>
            <img src="/mascots/parrot-idle.webp" alt="" style={{ width: code === "egg" ? 18 : 28 + stages.findIndex((item) => item[0] === code) * 4, filter: pet.stage < stages.findIndex((item) => item[0] === code) ? "grayscale(1)" : "none" }} />
            <small>{label}</small>
          </div>
        ))}
      </div>
      <div className="row-2" style={{ marginTop: 16 }}>
        <button type="button" className="nw-go" disabled={feeding || loading} onClick={() => void feed()}>🍪 Покормить · ×{pet.crackers}</button>
        <button type="button" className="nw-ghost" onClick={() => navigate("/shop")}>Наряды</button>
      </div>
      {note && <p className="fine">{note}</p>}
      <p className="fine">Крекеры — награда за уроки. Пропустишь день — Яппо загрустит, а друзья увидят это в рейтинге.</p>
    </div>
  );
}

export function RescueScreen() {
  const { setUser, notify } = useApp();
  const navigate = useNavigate();
  const [steps, setSteps] = useState<{ prompt: string; options: string[]; answer: number }[]>([]);
  const [at, setAt] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [shield, setShield] = useState<{ cost: number; free_left: number; coins: number } | null>(null);

  useEffect(() => {
    api<{ lesson: { steps: { prompt: string; options: string[]; answer: number }[] }; shield: { cost: number; free_left: number; coins: number } }>("/api/shield")
      .then((data) => {
        setSteps(data.lesson.steps);
        setShield(data.shield);
      })
      .catch((error: Error) => notify(error.message));
  }, [notify]);

  async function answer(index: number) {
    const step = steps[at];
    if (!step) return;
    setPicked(index);
    if (index !== step.answer) {
      void api("/api/mistakes", { method: "POST", body: JSON.stringify({ phrase: step.options[step.answer], translation: step.prompt, ok: false }) }).catch(() => undefined);
      notify("Почти. Правильный вариант подсветится в ошибках.");
      return;
    }
    if (at + 1 < steps.length) {
      window.setTimeout(() => {
        setAt((value) => value + 1);
        setPicked(null);
      }, 280);
      return;
    }
    try {
      const saved = await api<{ user: User }>("/api/rescue/complete", { method: "POST" });
      setUser(saved.user);
      haptic("success");
      notify("Серия горит дальше.");
      navigate("/");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Не сохранилось");
    }
  }

  async function buy() {
    try {
      const saved = await api<{ user: User }>("/api/shield", { method: "POST" });
      setUser(saved.user);
      haptic("success");
      notify("Щит на сегодня поставлен. Серия не погаснет.");
      navigate("/");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Щит не открылся");
    }
  }

  const step = steps[at];
  return (
    <div className="rescue-screen">
      <Back title="Серия" />
      <h2>Серия скоро погаснет</h2>
      <p className="fine">Один короткий урок — и огонь горит дальше. Щит можно поставить звёздами, которые уже есть на счету.</p>
      {step && (
        <div className="glass-card" style={{ marginTop: 16 }}>
          <p>{step.prompt}</p>
          {step.options.map((option, index) => (
            <button key={option} type="button" className="nw-ghost" onClick={() => void answer(index)} disabled={picked != null && picked === step.answer}>
              {option}
            </button>
          ))}
        </div>
      )}
      <button type="button" className="nw-gold" onClick={() => void buy()}>
        Щит серии <small>{shield?.free_left ? `бесплатно · ещё ${shield.free_left}` : `${shield?.cost || 30} ★`}</small>
      </button>
      <p className="fine">С Premium — 2 щита в месяц. Сейчас звёзд: {shield?.coins ?? "—"}.</p>
    </div>
  );
}

export function MistakesScreen() {
  const { notify } = useApp();
  const [items, setItems] = useState<{ phrase: string; translation: string; misses: number }[]>([]);
  const [at, setAt] = useState(0);
  const [show, setShow] = useState(false);

  useEffect(() => {
    api<{ items: { phrase: string; translation: string; misses: number }[] }>("/api/mistakes")
      .then((data) => setItems(data.items))
      .catch((error: Error) => notify(error.message));
  }, [notify]);

  const card = items[at];
  async function grade(ok: boolean) {
    if (!card) return;
    await api("/api/mistakes/grade", { method: "POST", body: JSON.stringify({ phrase: card.phrase, ok }) }).catch(() => undefined);
    setShow(false);
    setAt((value) => value + 1);
  }

  return (
    <div className="miss-screen">
      <Back title="Мои ошибки" />
      <p className="fine">Две минуты на то, что вчера не село. Яппо не торопит.</p>
      {!card ? (
        <div className="glass-card" style={{ marginTop: 16 }}>
          <h2>{items.length ? "На сегодня хватит" : "Пока пусто"}</h2>
          <p>Ошибки появятся сами, когда фраза не совпадёт. Потом я напомню: «Повторим 5 слов?»</p>
        </div>
      ) : (
        <div className="glass-card" style={{ marginTop: 16 }}>
          <p className="kicker">{at + 1} из {items.length}</p>
          <h2>{card.phrase}</h2>
          {show && <p>{card.translation}</p>}
          {!show ? (
            <button type="button" className="nw-go" onClick={() => setShow(true)}>Показать перевод</button>
          ) : (
            <div className="row-2">
              <button type="button" className="nw-ghost" onClick={() => void grade(false)}>Ещё раз</button>
              <button type="button" className="nw-go" onClick={() => void grade(true)}>Вспомнил</button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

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
      <p className="fine">За каждого друга, пришедшего по открытке, — крекеры и звёзды.</p>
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
  const { user, notify, refresh } = useApp();
  const navigate = useNavigate();
  const sub = user?.home?.subscription;
  const [busy, setBusy] = useState(false);

  async function cancel() {
    setBusy(true);
    try {
      await api("/api/subscription/cancel", { method: "POST" });
      await refresh();
      notify("Автопродление выключено. Доступ останется до конца оплаченного срока.");
    } catch (error) {
      notify(error instanceof Error ? error.message : "Не удалось отменить");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="sub-screen">
      <Back title="Подписка" />
      <div className="glass-card" style={{ marginTop: 18 }}>
        <div className="screen-top">
          <div>
            <h2>Yappo Premium</h2>
            <p className="fine">{sub?.plan === "year" ? "Годовая оплата" : "Месячная подписка"}</p>
          </div>
          <b style={{ marginLeft: "auto", background: "#6bf5a0", color: "#04230f", borderRadius: 10, padding: "4px 8px" }}>{sub?.active ? "АКТИВНА" : "НЕТ"}</b>
        </div>
        <p>Стоимость <b style={{ float: "right" }}>{sub?.price || "199 ₽ в месяц"}</b></p>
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
          Перейти на год — {sub.year_rub.toLocaleString("ru-RU")} ₽ <small style={{ color: "#6bf5a0" }}>выгода {sub.year_save} ₽</small>
        </button>
      )}
      <button type="button" className="nw-danger" disabled={busy || !sub?.active} onClick={() => void cancel()}>Отменить подписку</button>
      <p className="fine">Отмена в один шаг. Доступ сохранится до {sub?.until_label || "конца срока"}, деньги за оплаченный срок не сгорают. Управлять можно и в Telegram: Настройки → Мои Stars.</p>
      <p className="fine"><Link to="/terms">Условия</Link> · <Link to="/privacy">Конфиденциальность</Link> · <a href="https://t.me/vraelstudio">Поддержка</a></p>
    </div>
  );
}
