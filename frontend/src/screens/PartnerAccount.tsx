import { Orbit } from "../partners/Orbit";
import { Link } from "react-router-dom";
import { FormEvent, useState } from "react";
import { message, Offer, partnerApi, Profile } from "../partners/api";
import { TelegramWidget } from "../partners/Landing";

function passwordScore(password: string) {
  let score = 0;
  if (password.length >= 12) score += 1;
  if (password.length >= 16) score += 1;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) score += 1;
  if (/\d/.test(password) || /[^A-Za-z0-9]/.test(password)) score += 1;
  return Math.min(4, score);
}

export function needsVerify(profile: Profile | null) {
  if (!profile) return false;
  if (profile.email && !profile.email_verified && profile.smtp !== false) return true;
  if (profile.phone && !profile.phone_verified) return true;
  return false;
}

export function AuthPanel({ mode, offer, note, onNote, onDone }: {
  mode: "login" | "register" | "forgot";
  offer: Offer | null;
  note: string;
  onNote: (value: string) => void;
  onDone: (result: { link?: string }) => void;
}) {
  const [channel, setChannel] = useState("email");
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [audience, setAudience] = useState("");
  const [title, setTitle] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [resetSent, setResetSent] = useState(false);
  const [phoneLink, setPhoneLink] = useState("");
  const score = passwordScore(password);
  const labels = ["Слабый", "Так себе", "Нормальный", "Хороший", "Надёжный"];

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    onNote("");
    try {
      if (mode === "login") {
        await partnerApi("/api/partners/login", { method: "POST", body: JSON.stringify({ login, password }) });
        onDone({});
        return;
      }
      if (mode === "register") {
        const body = channel === "email"
          ? { channel: title, audience: Number(audience || 0), email: login, password }
          : { channel: title, audience: Number(audience || 0), phone: login, password };
        const data = await partnerApi<{ link?: string; hint?: string }>("/api/partners/register", { method: "POST", body: JSON.stringify(body) });
        if (data.hint) onNote(data.hint);
        onDone({ link: data.link });
        return;
      }
      if (!resetSent) {
        const data = await partnerApi<{ need: string; link?: string }>("/api/partners/password/forgot", { method: "POST", body: JSON.stringify({ login }) });
        setResetSent(true);
        setPhoneLink(data.link || "");
        onNote(data.need === "phone" ? "Откройте бота и отправьте номер. Код придёт в Telegram." : "Если кабинет есть, код уже ушёл на почту.");
        return;
      }
      await partnerApi("/api/partners/password/reset", { method: "POST", body: JSON.stringify({ login, code, password }) });
      onNote("Пароль обновлён. Теперь можно войти.");
    } catch (error) {
      onNote(message(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <form className="p-card p-auth" onSubmit={(event) => void submit(event)}>
        <h1 className="h">{mode === "login" ? "Вход в кабинет" : mode === "register" ? "Стать партнёром" : "Новый пароль"}</h1>
        <p className="p-muted">
          {mode === "register"
            ? "Укажите канал и выберите способ подтверждения. Пароль — от 12 символов."
            : "Войдите по почте или номеру телефона."}
        </p>
        {mode === "register" && (
          <>
            <div className="p-seg">
              <button type="button" className={channel === "email" ? "on" : ""} onClick={() => setChannel("email")}>Почта</button>
              <button type="button" className={channel === "phone" ? "on" : ""} onClick={() => setChannel("phone")}>Телефон</button>
            </div>
            <input className="p-field" placeholder="Название канала" value={title} onChange={(event) => setTitle(event.target.value)} />
            <input className="p-field" inputMode="numeric" placeholder="Подписчиков, примерно" value={audience} onChange={(event) => setAudience(event.target.value)} />
          </>
        )}
        <input className="p-field" placeholder={mode === "register" && channel === "phone" ? "Телефон" : "Почта или телефон"} value={login} onChange={(event) => setLogin(event.target.value)} autoComplete="username" />
        {(mode !== "forgot" || resetSent) && (
          <input className="p-field" type="password" placeholder={mode === "forgot" ? "Новый пароль" : "Пароль"} value={password} onChange={(event) => setPassword(event.target.value)} autoComplete={mode === "login" ? "current-password" : "new-password"} />
        )}
        {(mode === "register" || (mode === "forgot" && resetSent)) && (
          <div className="p-meter" aria-hidden="true">
            {[0, 1, 2, 3].map((index) => <span key={index} className={score > index ? `on s${score}` : ""} />)}
            <em>{password ? labels[score] : "Пароль от 12 символов"}</em>
          </div>
        )}
        {mode === "forgot" && resetSent && (
          <input className="p-field" placeholder="Код из письма или Telegram" value={code} onChange={(event) => setCode(event.target.value)} />
        )}
        {phoneLink && <p><a className="p-tg" href={phoneLink}>Открыть бота и отправить номер</a></p>}
        {note && <p role="status" className="p-muted">{note}</p>}
        <button disabled={busy} className="p-btn" type="submit">{mode === "login" ? "Войти" : mode === "register" ? "Создать кабинет" : resetSent ? "Сохранить пароль" : "Прислать код"}</button>
        <p className="p-muted">
          {mode === "login" && <><a href="/partners/forgot">Забыли пароль?</a> · <a href="/partners/register">Регистрация</a></>}
          {mode === "register" && (
            <>
              Уже есть кабинет? <a href="/partners/login">Войти</a>
              {offer?.smtp === false && <><br />Письма сейчас могут не уйти — заявку всё равно рассмотрит владелец.</>}
            </>
          )}
          {mode === "forgot" && <a href="/partners/login">Вернуться ко входу</a>}
        </p>
        {mode === "login" && offer?.bot_username && <TelegramWidget bot={offer.bot_username} />}
      </form>
    </div>
  );
}

export function VerifyBox({ profile, link, onVerified, onLink, onNote }: {
  profile: Profile | null;
  link: string;
  onVerified: () => void;
  onLink: (value: string) => void;
  onNote: (value: string) => void;
}) {
  const [code, setCode] = useState("");
  const email = Boolean(profile?.email && !profile.email_verified);
  return (
    <form className="p-card" style={{ maxWidth: 520 }} onSubmit={(event) => {
      event.preventDefault();
      if (!email) return;
      partnerApi("/api/partners/verify-email", { method: "POST", body: JSON.stringify({ code }) })
        .then(onVerified)
        .catch((error: Error) => onNote(error.message));
    }}>
      <h2 className="h">Подтвердите контакт</h2>
      {email ? (
        <>
          <p className="p-muted">Мы отправили 6 цифр на {profile?.email}. Код действует 15 минут.</p>
          <input className="p-field" placeholder="Код из письма" value={code} onChange={(event) => setCode(event.target.value)} />
          <button className="p-btn green" style={{ marginTop: 12 }} type="submit">Подтвердить почту</button>
        </>
      ) : (
        <p className="p-muted">Откройте бота и отправьте номер, который указали при регистрации. СМС нет.</p>
      )}
      <button type="button" className="p-ghost" style={{ marginTop: 8 }} onClick={() => {
        partnerApi<{ link?: string }>("/api/partners/resend", { method: "POST" })
          .then((data) => {
            if (data.link) onLink(data.link);
            onNote(email ? "Новый код отправили, если почта настроена." : "Ссылка обновлена.");
          })
          .catch((error: Error) => onNote(error.message));
      }}>Прислать ещё раз</button>
      {link && <p style={{ marginTop: 12 }}><a className="p-tg" href={link}>Открыть бота и отправить номер</a></p>}
    </form>
  );
}

export function ApplyForm({ profile, onDone }: { profile: Profile; onDone: (profile: Profile) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = profile.status === "pending";
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || pending) return;
    const values = new FormData(event.currentTarget);
    setBusy(true);
    try {
      onDone(await partnerApi<Profile>("/api/partners/apply", {
        method:"POST", body: JSON.stringify({ channel: values.get("channel"), audience: Number(values.get("audience")) })
      }));
    } catch (reason) { setError(message(reason)); }
    finally { setBusy(false); }
  }
  return <div className="p-access">
    <Orbit />
    <form className="p-card p-auth" onSubmit={submit}>
      <div className="p-kicker">Обзор</div>
      <h1>{pending ? "Заявка на проверке" : "Заявка партнёра"}</h1>
      {pending ? <>
        <p>Когда заявку одобрят, здесь появятся баланс, первая ссылка и статистика.</p>
        <Link to="/partners/materials" className="p-ghost">Посмотреть материалы</Link>
      </> : <>
        <input className="p-field" name="channel" placeholder="Название канала" required defaultValue={profile.channel} />
        <input className="p-field" name="audience" type="number" min="0" placeholder="Подписчиков, примерно" />
        <button className="p-btn" disabled={busy}>Отправить заявку</button>
      </>}
      {profile.email && profile.smtp === false && !profile.email_verified &&
        <p className="p-muted">Письма сейчас не отправляются. Владелец всё равно рассмотрит заявку.</p>}
      {error && <p role="alert">{error}</p>}
    </form>
  </div>;
}
