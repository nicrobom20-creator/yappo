import { ArrowRightIcon } from "@phosphor-icons/react/dist/csr/ArrowRight";
import { CheckCircleIcon } from "@phosphor-icons/react/dist/csr/CheckCircle";
import { EyeIcon } from "@phosphor-icons/react/dist/csr/Eye";
import { EyeSlashIcon } from "@phosphor-icons/react/dist/csr/EyeSlash";
import { EnvelopeOpenIcon } from "@phosphor-icons/react/dist/csr/EnvelopeOpen";
import { ApiError } from "../api";
import { FormEvent, useEffect, useId, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Orbit } from "../partners/Orbit";
import { MailDelivery, message, Offer, partnerApi, Profile } from "../partners/api";
import { TelegramWidget } from "../partners/Landing";

// Only infer the old verification policy for servers that omit the flag.
function emailVerification(profile: Profile) {
  return profile.email_verification_required ??
    Boolean(profile.email && !profile.email_verified && profile.smtp !== false);
}

export function needsVerify(profile: Profile | null, telegram: boolean) {
  if (!profile) return false;
  if (profile.email_verification_required) return true;
  const email = emailVerification(profile);
  // Existing Telegram accounts keep access. Phone confirmation is for legacy web logins only.
  if (telegram) return profile.status === "pending" && profile.has_credentials && email;
  return email || Boolean(profile.phone && !profile.phone_verified);
}

function PasswordField({ current = false, label }: { current?: boolean; label: string }) {
  const id = useId();
  const [revealed, reveal] = useState(false);
  const [score, rate] = useState(0);
  const [problem, warn] = useState("");
  function check(input: HTMLInputElement) {
    if (current) return;
    const value = input.value;
    const length = Array.from(value).length;
    const error = new TextEncoder().encode(value).length > 72 ? "Сократите пароль до 72 байт."
      : length && length < 12 ? "Минимум 12 символов." : "";
    input.setCustomValidity(error);
    warn(error);
    rate(Number(length >= 12) + Number(length >= 16) + Number(/[a-z]/.test(value) && /[A-Z]/.test(value))
      + Number(/\d|[^A-Za-z0-9]/.test(value)));
  }
  return <div className="p-control">
    <label htmlFor={id}>{label}</label>
    <div className="p-secret">
      <input id={id} className="p-field" name="password" type={revealed ? "text" : "password"}
        required autoComplete={current ? "current-password" : "new-password"} placeholder={current ? "Пароль" : "От 12 символов"}
        minLength={current ? undefined : 12} autoCapitalize="none" autoCorrect="off" spellCheck={false}
        aria-describedby={current ? undefined : id + "-hint"} onChange={event => check(event.currentTarget)} />
      <button type="button" onClick={() => reveal(!revealed)} aria-controls={id}
        aria-label={revealed ? "Скрыть пароль" : "Показать пароль"}>
        {revealed ? <EyeSlashIcon size={21} /> : <EyeIcon size={21} />}
      </button>
    </div>
    {!current && <div className="p-secret-hint">
      <small id={id + "-hint"}>{problem || "Используйте уникальный пароль."}</small>
      <div className="p-meter" aria-hidden="true">
        {[1, 2, 3, 4].map(n => <span key={n} className={n <= score ? "on" : ""} />)}
      </div>
    </div>}
  </div>;
}

const publicChannel = /^(?:@[a-z][a-z0-9_]{3,31}|(?:https:\/\/)?t\.me\/[a-z][a-z0-9_]{3,31}\/?)$/i;
type Application = { channel: string; audience: number; channel_url: string; promotion: string; email?: string; password?: string };

function ApplicationForm({ profile, onSend }: { profile?: Profile; onSend: (body: Application) => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const repeat = profile?.status === "rejected";
  const credentials = !repeat || !profile?.has_credentials;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const values = new FormData(event.currentTarget);
    const field = (name: string) => String(values.get(name) || "").trim();
    setBusy(true);
    setError("");
    try {
      await onSend({
        channel: field("channel"), audience: Number(field("audience") || 0),
        channel_url: field("channel_url"), promotion: field("promotion"),
        ...(credentials ? { email: field("email"), password: String(values.get("password")) } : {}),
      });
    } catch (reason) { setError(message(reason)); }
    finally { setBusy(false); }
  }
  return <form className="p-card p-auth p-application" onSubmit={submit} aria-busy={busy}>
    <header>
      <h1>{repeat ? <>Новая <em>заявка</em></> : <>Стать <em>партнёром</em></>}</h1>
      <p className="p-muted">{repeat ? "Обновите информацию о канале и отправьте заявку ещё раз."
        : "Укажите почту для входа в кабинет и расскажите о своём канале."}</p>
    </header>
    {credentials && <fieldset disabled={busy}>
      <legend>Вход в кабинет</legend>
      <label className="p-control">Электронная почта
        <input className="p-field" type="email" name="email" required placeholder="name@example.com"
          autoComplete="email" autoCapitalize="none" autoCorrect="off" spellCheck={false} maxLength={255}
          onChange={event => {
            const field = event.currentTarget;
            field.setCustomValidity(!field.value || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(field.value.trim())
              ? "" : "Проверьте адрес электронной почты.");
          }} />
      </label>
      <PasswordField label="Придумайте пароль" />
    </fieldset>}
    <fieldset disabled={busy}>
      <legend>Ваш канал</legend>
      <div className="p-channel-pair">
        <label className="p-control">Название
          <input className="p-field" name="channel" required minLength={2} maxLength={128}
            placeholder="Название канала" defaultValue={profile?.channel} autoComplete="off"
            onChange={event => {
              const field = event.currentTarget;
              field.setCustomValidity(Array.from(field.value.trim()).length >= 2 ? "" : "В названии нужно хотя бы два символа.");
            }} />
        </label>
        <label className="p-control">Подписчики
          <input className="p-field" name="audience" inputMode="numeric" placeholder="0"
            defaultValue={profile?.audience} autoComplete="off" onChange={event => {
              const field = event.currentTarget;
              field.setCustomValidity(/^\d*$/.test(field.value) && Number(field.value) <= 1_000_000_000
                ? "" : "Укажите целое число от 0 до 1 000 000 000.");
            }} />
        </label>
      </div>
      <label className="p-control">
        <span>Ссылка на канал <small>Необязательно</small></span>
        <input className="p-field" name="channel_url" placeholder="@channel или t.me/channel"
          maxLength={160} defaultValue={profile?.channel_url} autoComplete="off" spellCheck={false}
          autoCapitalize="none" autoCorrect="off" onChange={event => {
            const field = event.currentTarget;
            const value = field.value.trim();
            field.setCustomValidity(!value || publicChannel.test(value)
              ? "" : "Введите публичный адрес вида @channel или https://t.me/channel.");
          }} />
      </label>
      <label className="p-control">
        <span>План продвижения <small>Необязательно</small></span>
        <textarea className="p-field" name="promotion" maxLength={300} rows={2}
          defaultValue={profile?.promotion} placeholder="Как расскажете о Yappo своей аудитории?" />
      </label>
    </fieldset>
    {error && <p role="alert">{error}</p>}
    <button className="p-btn" type="submit" disabled={busy}>
      {busy ? "Отправляем…" : profile ? "Отправить заявку" : "Создать кабинет"}
      <ArrowRightIcon size={19} />
    </button>
    {!profile && <p className="p-muted">Уже есть кабинет? <Link to="/partners/login">Войти</Link></p>}
  </form>;
}

export function AuthPanel({ mode, offer, note, onNote, onDone }: {
  mode: "login" | "register" | "forgot";
  offer: Offer | null;
  note: string;
  onNote: (value: string) => void;
  onDone: (delivery?: MailDelivery) => void;
}) {
  const [login, setLogin] = useState("");
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [resetSent, setResetSent] = useState(false);
  const [phoneLink, setPhoneLink] = useState("");
  const emailUnavailable = mode === "forgot" && !resetSent && offer?.smtp === false;
  const blockEmailRequest = mode === "forgot" && !resetSent && login.includes("@") && (!offer || emailUnavailable);

  if (mode === "register") return <div>
    {note && <p role="alert">{note}</p>}
    <ApplicationForm onSend={async body => {
      const {need, email_verification_required, resend_after} = await partnerApi<MailDelivery>(
        "/api/partners/register", { method: "POST", body: JSON.stringify(body) });
      onDone({need, email_verification_required, resend_after});
    }} />
  </div>;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || blockEmailRequest) return;
    const password = new FormData(event.currentTarget).get("password");
    setBusy(true);
    onNote("");
    try {
      if (mode === "login") {
        await partnerApi("/api/partners/login", { method: "POST", body: JSON.stringify({ login, password }) });
        onDone();
        return;
      }
      if (!resetSent) {
        const data = await partnerApi<{ need: string; link?: string }>("/api/partners/password/forgot", { method: "POST", body: JSON.stringify({ login }) });
        setResetSent(true);
        setPhoneLink(data.link || "");
        onNote(data.need === "phone" ? "Откройте бота и отправьте номер. Код придёт в Telegram."
          : "Если для этого адреса доступно восстановление, проверьте входящие и спам.");
        return;
      }
      await partnerApi("/api/partners/password/reset", { method: "POST", body: JSON.stringify({ login, code, password }) });
      setResetSent(false);
      setCode("");
      setPhoneLink("");
      onNote("Пароль обновлён. Теперь можно войти.");
    } catch (error) {
      onNote(message(error));
    } finally {
      setBusy(false);
    }
  }

  return <form className="p-card p-auth" onSubmit={submit}>
    <h1>{mode === "login" ? "Вход в кабинет" : "Новый пароль"}</h1>
    <label className="p-control">Почта или телефон
      <input className="p-field" placeholder="Почта или телефон" value={login} required
        onChange={event => {
          setLogin(event.target.value);
          if (resetSent) {
            setResetSent(false);
            setCode("");
            setPhoneLink("");
            onNote("");
          }
        }} autoComplete="username" autoCapitalize="none" />
    </label>
    {emailUnavailable && <p className="p-muted" role="status">Восстановление по почте временно недоступно.
      {" "}Если к кабинету привязан телефон, введите его номер. Для восстановления по почте
      {" "}<a href="https://t.me/vraelstudio">напишите в поддержку</a>.</p>}
    {(mode === "login" || resetSent) && <PasswordField current={mode === "login"} label={mode === "login" ? "Пароль" : "Новый пароль"} />}
    {mode === "forgot" && resetSent && (
      <input className="p-field" aria-label="Код из письма или Telegram" required autoComplete="one-time-code"
        placeholder="Код из письма или Telegram" value={code} onChange={event => setCode(event.target.value)} />
    )}
    {phoneLink && <p><a className="p-tg" href={phoneLink}>Открыть бота и отправить номер</a></p>}
    {note && <p role="status" className="p-muted">{note}</p>}
    <button disabled={busy || blockEmailRequest} className="p-btn" type="submit">{mode === "login" ? "Войти" : resetSent ? "Сохранить пароль" : "Прислать код"}</button>
    <p className="p-muted">{mode === "login"
      ? <><Link to="/partners/forgot">Забыли пароль?</Link> · <Link to="/partners/register">Регистрация</Link></>
      : <Link to="/partners/login">Вернуться ко входу</Link>}</p>
    {mode === "login" && offer?.bot_username && <TelegramWidget bot={offer.bot_username} />}
  </form>;
}

export function VerifyBox({ profile, link, onVerified, onLink }: {
  profile: Profile;
  link: string;
  onVerified: () => void;
  onLink: (value: string) => void;
}) {
  const email = emailVerification(profile);
  const [code, setCode] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const locked = useRef(false);
  const [action, setAction] = useState<"verify" | "resend" | "verified">();
  const [error, setError] = useState("");
  const [delayed, setDelayed] = useState(profile.need === "owner" || profile.smtp === false);
  const [notice, setNotice] = useState("");
  const [now, setNow] = useState(Date.now);
  const [next, setNext] = useState(now + 1000 * (profile.resend_after || 0));
  const wait = Math.max(0, Math.ceil((next - now) / 1000));
  const id = useId();

  // Count down from an absolute deadline so pausing a WebView doesn't add time.
  useEffect(() => {
    if (!wait) return;
    const tick = () => setNow(Date.now());
    const timer = window.setTimeout(tick, 1000);
    document.addEventListener("visibilitychange", tick);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [now, wait]);
  function cooldown(seconds = 0) {
    const start = Date.now();
    setNext(start + Math.max(0, seconds) * 1000);
    setNow(start);
  }
  async function send(digits?: string) {
    if (locked.current || (digits === undefined && wait)) return;
    locked.current = true;
    setError("");
    setNotice("");
    setAction(digits ? "verify" : "resend");
    try {
      if (digits) {
        await partnerApi("/api/partners/verify-email", {method: "POST", body: JSON.stringify({code: digits})});
        setAction("verified");
        setCode("");
        onVerified();
        return; // Stay locked until /me has confirmed the new status.
      }
      const result = await partnerApi<MailDelivery & {link?: string}>("/api/partners/resend", {method: "POST"});
      if (result.link) onLink(result.link);
      setCode("");
      cooldown(result.resend_after);
      setDelayed(result.need === "owner");
      if (result.need !== "owner") setNotice(email ? "Новый код отправлен. Проверьте входящие и спам." : "Ссылка обновлена.");
    } catch (reason) {
      setError(message(reason));
      if (digits) {
        setCode("");
        input.current?.focus();
      } else if (reason instanceof ApiError && reason.status === 429) {
        const detail = reason.detail as {resend_after?: number} | null;
        cooldown(detail?.resend_after ?? 60);
      }
    }
    locked.current = false;
    setAction(undefined);
  }
  function enter(value: string) {
    if (locked.current) return;
    const digits = value.replace(/\D/g, "");
    if (digits.length > 6) {
      setError("Вставьте только шесть цифр из письма.");
      return;
    }
    setCode(digits);
    setError("");
    setNotice("");
    if (digits.length === 6) void send(digits);
  }
  return <section className="p-card p-auth p-verify" aria-labelledby={id}>
    <EnvelopeOpenIcon className="p-mail-art" size={40} weight="duotone" aria-hidden="true" />
    <h2 id={id}>{email ? <>Подтвердите <em>почту</em></> : "Подтвердите телефон"}</h2>
    {email ? <>
      <p className="p-muted">Введите 6 цифр из письма{profile.email && <> на <bdi>{profile.email}</bdi></>}. Код действует 15 минут.</p>
      {delayed && <p className="p-mail-delay" role="status">Письмо пока не отправлено. Заявка сохранена. Запросите код ещё раз, чтобы передать её на проверку.</p>}
      <label className="p-otp">
        <input aria-label="Код из письма" aria-invalid={Boolean(error)} aria-describedby={id + "-help"}
          ref={input} type="text" name="code" inputMode="numeric" autoComplete="one-time-code"
          pattern="[0-9]{6}" readOnly={!!action} value={code}
          onPaste={event => {
            event.preventDefault();
            enter(event.clipboardData.getData("text"));
          }}
          onChange={event => enter(event.currentTarget.value)} />
        {Array.from({length: 6}, (_, i) =>
          <span key={i} aria-hidden="true" className={i === code.length ? "next" : ""}>{code[i] || ""}</span>)}
      </label>
    </> : <p className="p-muted">Откройте бота и отправьте номер, который указали при регистрации.</p>}
    <div id={id + "-help"} role="status" className="p-muted">
      {error ? <p role="alert">{error}</p> : action === "verify" ? "Проверяем код…"
        : action === "verified" ? "Почта подтверждена." : notice || (email && "Проверим код автоматически после шестой цифры.")}
    </div>
    <button type="button" className="p-ghost" disabled={!!action || wait > 0} onClick={() => void send()}>
      {action === "resend" ? "Отправляем…" : wait ? "Повторить через " + wait + " с" : "Прислать ещё раз"}
    </button>
    {!email && link && <p><a className="p-tg" href={link}>Открыть бота и отправить номер</a></p>}
  </section>;
}

export function ApplyForm({ profile, onDone, checking, onCheck }: {
  profile: Profile; onDone: (profile: Profile) => void;
  checking: boolean; onCheck: () => void;
}) {
  return <div className="p-access">
    <Orbit />
    {profile.status === "pending" ? <article className="p-card p-auth p-submitted">
      <CheckCircleIcon size={42} weight="duotone" />
      <h1>Заявка на проверке</h1>
      <p><bdi>{profile.channel}</bdi>{!!profile.audience && " · " + profile.audience.toLocaleString("ru-RU") + " подписчиков"}</p>
      <p className="p-muted">После одобрения здесь появятся ваша ссылка, баланс и статистика.</p>
      <button type="button" className="p-btn" onClick={onCheck} disabled={checking} aria-busy={checking}>
        {checking ? "Проверяем…" : "Проверить статус"}
      </button>
      <Link to="/partners/materials" className="p-ghost">Посмотреть материалы</Link>
    </article> : <ApplicationForm profile={profile} onSend={async body => {
      const result = await partnerApi<Profile>("/api/partners/apply", { method: "POST", body: JSON.stringify(body) });
      onDone(result);
      window.scrollTo(0, 0);
    }} />}
  </div>;
}
