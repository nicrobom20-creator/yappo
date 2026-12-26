import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ArrowUpRightIcon } from "@phosphor-icons/react/dist/csr/ArrowUpRight";
import { SquaresFourIcon } from "@phosphor-icons/react/dist/csr/SquaresFour";
import { LinkSimpleIcon } from "@phosphor-icons/react/dist/csr/LinkSimple";
import { TicketIcon } from "@phosphor-icons/react/dist/csr/Ticket";
import { WalletIcon } from "@phosphor-icons/react/dist/csr/Wallet";
import { ImagesIcon } from "@phosphor-icons/react/dist/csr/Images";
import { SignOutIcon } from "@phosphor-icons/react/dist/csr/SignOut";
import { ApiError } from "../api";
import { cookie, Dash, MailDelivery, Offer, Profile, partnerApi, miniInit, partnerToken, setPartnerToken, message } from "../partners/api";
import { Landing } from "../partners/Landing";
import { Orbit } from "../partners/Orbit";
import { Dashboard, Links } from "../partners/Dashboard";
import { Materials, Payouts, PromoCodes } from "../partners/Tools";
import { ApplyForm, AuthPanel, VerifyBox, needsVerify } from "./PartnerAccount";
import "../partners.css";

const tabs = [
  ["dashboard", "Обзор", SquaresFourIcon], ["links", "Ссылки", LinkSimpleIcon],
  ["promo", "Промокоды", TicketIcon], ["payouts", "Выплаты", WalletIcon], ["materials", "Материалы", ImagesIcon],
] as const;

export function PartnersPage() {
  const { pathname, search, hash } = useLocation();
  const navigate = useNavigate();
  const route = pathname.split("/")[2] || "";
  const page = route === "dashboard" && hash === "#links" ? "links" : route;
  const authPage = page === "login" || page === "register" || page === "forgot";
  const cabinet = tabs.some(([path]) => path === page);
  const [useBrowserLogin, setUseBrowserLogin] = useState(!miniInit);
  const telegram = Boolean(partnerToken());
  const loggedIn = telegram || (useBrowserLogin && Boolean(cookie("yappo_partner_csrf")));
  const loginPath = miniInit ? "/partners/telegram" : "/partners/login";
  const [offer, setOffer] = useState<Offer | null>(null);
  const [profile, setProfile] = useState<Dash | null>(null);
  // Payout responses contain balances but not the dashboard's period and series.
  const mergePayout = useCallback((data: Profile) => {
    setProfile(current => current ? { ...current, ...data } : null);
  }, []);
  const [verifyLink, setVerifyLink] = useState("");
  const [signup, setSignup] = useState<MailDelivery>();
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [toast, setToast] = useState("");
  const timer = useRef(0);
  const exchange = useRef("");
  const partnerBot = offer?.partners_bot_username || offer?.bot_username || "YappoLang_Bot";
  const botHref = "https://t.me/" + partnerBot + "?start=partner";

  useEffect(() => {
    const meta = document.querySelector('meta[name="theme-color"]');
    const color = meta?.getAttribute("content") || "";
    const title = document.title;
    document.title = "Партнёрская программа · Yappo";
    meta?.setAttribute("content", "#080710");
    window.Telegram?.WebApp?.ready();
    return () => {
      clearTimeout(timer.current);
      document.title = title;
      meta?.setAttribute("content", color);
    };
  }, []);
  useEffect(() => {
    setError("");
    setNote("");
    if (hash && ["#how","#calc","#terms","#faq"].includes(hash)) {
      requestAnimationFrame(() => document.getElementById(hash.slice(1))?.scrollIntoView());
    } else window.scrollTo(0, 0);
  }, [page, hash, attempt]);

  useEffect(() => {
    if (cabinet || page === "enter" || page === "telegram") return;
    const controller = new AbortController();
    partnerApi<Offer>("/api/partners/offer", { signal: controller.signal }).then(setOffer)
      .catch(reason => { if (!controller.signal.aborted) setError(message(reason)); });
    return () => controller.abort();
  }, [cabinet, page, attempt]);

  useEffect(() => {
    if (page !== "telegram") return;
    if (!miniInit) {
      setError("Откройте кабинет из партнёрского бота или отправьте ему /link для входа в браузере.");
      return;
    }
    const controller = new AbortController();
    partnerApi<{token: string}>("/api/partners/auth/telegram", {
      method: "POST", body: JSON.stringify({ init_data: miniInit }), signal: controller.signal,
    }).then(data => {
      if (controller.signal.aborted) return;
      setPartnerToken(data.token);
      setProfile(null);
      navigate("/partners/dashboard", { replace: true });
    }).catch(reason => {
      if (!controller.signal.aborted) setError(message(reason));
    });
    return () => controller.abort();
  }, [page, navigate, attempt]);

  useEffect(() => {
    if (page !== "enter" && page !== "login") return;
    const win = window as Window & { onTelegramAuth?: (user: unknown) => void };
    let active = true;
    const enter = (type: "link" | "widget", body: unknown) => {
      partnerApi<{token: string}>("/api/partners/auth/" + type, { method: "POST", body: JSON.stringify(body) })
        .then(data => {
          if (type === "widget" && !active) return;
          setPartnerToken(data.token);
          setProfile(null);
          navigate("/partners/dashboard", { replace: true });
        }).catch(reason => setError(message(reason)));
    };
    if (page === "login") win.onTelegramAuth = user => enter("widget", user);
    else {
      const token = new URLSearchParams(hash.slice(1)).get("token") || new URLSearchParams(search).get("token");
      if (!token) setError("Ссылка неполная. Получите новую в Telegram.");
      else if (exchange.current !== token) {
        exchange.current = token;
        window.history.replaceState(window.history.state, "", pathname);
        enter("link", { token });
      }
    }
    return () => { active = false; delete win.onTelegramAuth; };
  }, [page, hash, search, pathname, navigate]);

  useEffect(() => {
    if (!cabinet || !loggedIn) return;
    const controller = new AbortController();
    let poll = 0;
    async function refresh() {
      try {
        const data = await partnerApi<Dash>("/api/partners/me", {signal: controller.signal});
        if (controller.signal.aborted) return;
        setProfile(data);
        if (checking && data.status === "pending") setNote("Заявка всё ещё на проверке.");
        if (!telegram && data.phone && !data.phone_verified) poll = window.setTimeout(refresh, 4000);
      } catch (reason) {
        if (controller.signal.aborted) return;
        if (reason instanceof ApiError && reason.status === 401) {
          if (telegram) setPartnerToken();
          setProfile(null);
          if (miniInit) {
            setUseBrowserLogin(false);
            setError("Сессия истекла. Войдите в кабинет заново.");
          } else window.location.replace("/partners/login");
        } else setError(message(reason));
      } finally {
        if (!controller.signal.aborted) setChecking(false);
      }
    }
    void refresh();
    return () => { controller.abort(); clearTimeout(poll); };
  }, [cabinet, loggedIn, telegram, attempt]);

  function flash(text: string) {
    setToast(text);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setToast(""), 2400);
  }
  async function leave() {
    try {
      if ((!miniInit || !telegram) && cookie("yappo_partner_csrf")) await partnerApi("/api/partners/logout", {method:"POST"});
      setPartnerToken();
      setUseBrowserLogin(!miniInit);
      setSignup(undefined);
      setProfile(null);
      navigate("/partners", {replace:true});
    } catch (reason) { setError(message(reason)); }
  }
  const retry = () => setAttempt(n => n + 1);
  const contact = profile && { ...signup, ...profile };
  const verify = needsVerify(contact, telegram);
  const verification = contact && <VerifyBox key={contact.email || contact.phone} profile={contact} link={verifyLink}
    onVerified={() => { setSignup(undefined); retry(); }} onLink={setVerifyLink} />;
  const active = profile?.status === "active";
  const menu = <nav className="p-tabs" aria-label="Разделы кабинета">
    {tabs.map(([path, title, Icon]) => (telegram && path === "promo" ? null :
      <Link key={path} to={"/partners/" + path} aria-current={page === path ? "page" : undefined}>
        <Icon size={20} weight={page === path ? "fill" : "regular"} />{title}
      </Link>))}
  </nav>;
  const badge = <Link className="p-logo" to="/partners">
    <img src="/partners-art/orbit-mark.webp" alt="" width="34" height="34" />Yappo
  </Link>;
  return <div className={"partners " + (cabinet ? "p-portal" : "p-public")}>
    <header className="p-top">
      {badge}
      {cabinet ? menu : <nav className="p-nav" aria-label="Программа">
        <a href="/partners#how">Как это работает</a><a href="/partners#terms">Условия</a>
        <a href="/partners#calc">Калькулятор</a><a href="/partners#faq">Вопросы</a>
      </nav>}
      {cabinet && loggedIn ? <div className="p-who">
        <div><b title={profile?.channel}>{profile?.channel || "Партнёр"}</b>
          {!!profile?.audience && <small>{profile.audience.toLocaleString("ru-RU")} подписчиков</small>}
        </div>
        <button type="button" className="p-exit" onClick={leave} aria-label="Выйти"><SignOutIcon size={19} /><span>Выйти</span></button>
      </div> : <Link className="p-login" to={loggedIn ? "/partners/dashboard" : loginPath}>
        {loggedIn ? "Кабинет" : "Войти"} <ArrowUpRightIcon size={16} /></Link>}
    </header>
    {page === "enter" || page === "telegram" ? <main className="p-wrap p-message" role="status">{error || "Открываем кабинет…"}
      {error && page === "telegram" && miniInit && <button className="p-text" onClick={retry}>Повторить</button>}
      {error && <Link className="p-ghost" to="/partners/login">Войти по почте или телефону</Link>}</main>
    : authPage ? <main className="p-wrap p-access"><Orbit phase={1} />
      <AuthPanel key={page} mode={page} offer={offer} note={error || note} onNote={setNote}
        onDone={delivery => {
          setSignup(delivery);
          setPartnerToken();
          setUseBrowserLogin(true);
          setProfile(null);
          setVerifyLink("");
          navigate("/partners/dashboard");
        }} />
      {error && <button className="p-text" onClick={retry}>Повторить загрузку</button>}
    </main>
    : !cabinet ? <Landing offer={offer} authed={loggedIn} botHref={botHref} error={error} onRetry={retry} />
    : <main className="p-main" key={verify ? "verification" : page}>
      {error && <p className="p-warning" role="alert">{error} <button onClick={retry}>Повторить</button></p>}
      {note && <p className="p-notice" role="status">{note}</p>}
      {!loggedIn ? <div className="p-message"><h1>Партнёрский кабинет</h1>
          {miniInit ? <Link className="p-btn" to={loginPath}>Войти через Telegram</Link>
            : <a className="p-btn" href={botHref}>Войти через Telegram</a>}
          <Link className="p-ghost" to="/partners/login">Войти по почте или телефону</Link></div>
        : !profile ? !error && <p className="p-message" role="status">Загружаем кабинет…</p>
        : verify ? verification
        : page === "materials" ? <Materials links={profile.links || []} codesEnabled={active && !telegram} pending={!active} />
        : !active ? <ApplyForm profile={profile} checking={checking} onCheck={() => {
          setChecking(true);
          retry();
        }} onDone={setProfile} />
        : page === "links" ? <Links profile={profile} update={setProfile} />
        : page === "payouts" ? <Payouts profile={profile} update={mergePayout} onFlash={flash} />
        : page === "promo" ? telegram ? <p>Промокоды доступны при входе по почте или телефону.</p> : <PromoCodes onFlash={flash} />
        : <Dashboard dash={profile} update={setProfile} telegram={telegram} onFlash={flash} />}
      {!verify && telegram && active && contact?.email_verification_required !== false &&
        profile.email && !profile.email_verified && profile.smtp && page === "dashboard" &&
        <details><summary>Подтвердить почту для восстановления доступа</summary>{verification}</details>}
      <footer><span>Yappo · Партнёрам</span><a href="https://t.me/vraelstudio">Поддержка <ArrowUpRightIcon /></a></footer>
    </main>}
    {toast && <div className="p-toast" role="status">{toast}</div>}
  </div>;
}
