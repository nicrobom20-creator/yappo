import { FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRightIcon } from "@phosphor-icons/react/dist/csr/ArrowUpRight";
import { CopyIcon } from "@phosphor-icons/react/dist/csr/Copy";
import { QrCodeIcon } from "@phosphor-icons/react/dist/csr/QrCode";
import { CheckIcon } from "@phosphor-icons/react/dist/csr/Check";
import { PlusIcon } from "@phosphor-icons/react/dist/csr/Plus";
import { Orbit } from "./Orbit";
import { Analytics, Dash, LinkRow, message, partnerApi, percent, Profile, rub, shortDate } from "./api";

export function Copy({ text, title = "Скопировать", icon = false }: { text: string; title?: string; icon?: boolean }) {
  const [status, setStatus] = useState("");
  const timer = useRef(0);
  useEffect(() => () => clearTimeout(timer.current), []);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setStatus("Скопировано");
    } catch { setStatus("Выделите текст и скопируйте вручную"); }
    clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setStatus(""), 2600);
  }
  return <div className="p-copy">
    <button type="button" className={icon ? "p-icon" : "p-ghost"} onClick={copy} aria-label={title}>
      {status === "Скопировано" ? <CheckIcon /> : <CopyIcon />}{!icon && title}
    </button>
    {status && <span role="status">{status}</span>}
  </div>;
}

function Campaign({ link }: { link: LinkRow }) {
  const [failed, setFailed] = useState(false);
  async function download() {
    try {
      const {default: qrcode} = await import("qrcode-generator");
      const qr = qrcode(0, "M");
      qr.addData(link.url);
      qr.make();
      const anchor = document.createElement("a");
      anchor.href = qr.createDataURL(10, 40);
      anchor.download = "yappo-" + link.code + ".gif";
      anchor.click();
      setFailed(false);
    } catch { setFailed(true); }
  }
  return <div className="p-campaign">
    <input aria-label="Адрес ссылки" value={link.url} readOnly onFocus={e => e.currentTarget.select()} />
    <Copy text={link.url} title="Скопировать ссылку" icon />
    <button className="p-icon" type="button" onClick={download} aria-label="Скачать QR" title="Скачать QR"><QrCodeIcon /></button>
    {failed && <p role="alert">Не удалось скачать QR. Попробуйте ещё раз.</p>}
  </div>;
}

export function Links({ profile, update }: { profile: Dash; update: (data: Dash) => void }) {
  const [title, setTitle] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function create(e: FormEvent) {
    e.preventDefault();
    if (busy || !title.trim()) return;
    setBusy(true);
    setError("");
    try {
      const data = await partnerApi<Profile>("/api/partners/links", {method:"POST",body:JSON.stringify({title:title.trim()})});
      update({...profile, ...data});
      setTitle("");
    } catch (reason) { setError(message(reason)); }
    finally { setBusy(false); }
  }
  return <>
    <h1>Мои <em>ссылки</em></h1>
    <p className="p-muted">Создайте отдельную ссылку для каждой публикации. Статистика показана за всё время.</p>
    <form className="p-inline" onSubmit={create}>
      <input className="p-field" placeholder="Название ссылки" aria-label="Название ссылки" required maxLength={80}
        value={title} onChange={event => setTitle(event.target.value)} />
      <button className="p-btn" disabled={busy || !title.trim()}><PlusIcon />Создать ссылку</button>
    </form>
    {error && <p role="alert">{error}</p>}
    <div className="p-split">{[...profile.links || []].reverse().map(link =>
      <article className="p-card" key={link.id}>
        <h2>{link.title}</h2><Campaign link={link} />
        <dl className="p-stats">
          <div><dt>Переходы</dt><dd>{link.clicks}</dd></div><div><dt>Регистрации</dt><dd>{link.signups}</dd></div>
          <div><dt>Покупки</dt><dd>{link.purchases}</dd></div><div><dt>Доход</dt><dd>{rub(link.earned)}</dd></div>
        </dl>
      </article>
    )}</div>
  </>;
}

function Chart({ dash, analytics }: { dash: Dash; analytics: Analytics | null }) {
  const [metric, setMetric] = useState<"clicks" | "starts" | "revenue">("revenue");
  const [cursor, setCursor] = useState<number | null>(null);
  const series = analytics?.series || (dash.series || []).filter(d => d.day <= new Date().toISOString().slice(0,10))
    .map(d => ({ day:d.day, revenue:d.amount, clicks:0, starts:0 }));
  const points = series.map(row => Number(row[metric]));
  const max = Math.max(0, ...points);
  const x = (n: number) => points.length > 1 ? n * 500 / (points.length - 1) : 250;
  const line = points.map((amount, index) => x(index) + "," + (104 - amount / (max || 1) * 96)).join(" ");
  const labels = {clicks:"Переходы",starts:"Регистрации",revenue:"Доход"};
  const focus = cursor == null ? null : series[cursor];
  const format = (n: number) => metric === "revenue" ? rub(n) : n.toLocaleString("ru-RU");
  return <article className="p-card p-chart">
    <div className="p-row">
      <h2>{labels[metric]}</h2>
      {analytics && <select aria-label="Показатель графика" value={metric} onChange={e => setMetric(e.target.value as typeof metric)}>
        <option value="revenue">Доход</option><option value="clicks">Переходы</option><option value="starts">Регистрации</option>
      </select>}
    </div>
    <div className="p-sum">{focus ? shortDate(focus.day) + " · " + format(Number(focus[metric])) :
      metric === "revenue" ? rub(analytics?.earned ?? dash.earned_period) : format(points.reduce((a,b) => a+b,0))}</div>
    {max ? <div className="p-plot">
      <svg viewBox="0 0 500 110" preserveAspectRatio="none" aria-hidden="true">
        <defs><linearGradient id="p-light" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#ae94ff" stopOpacity=".5"/><stop offset="1" stopColor="#6956c7" stopOpacity=".02"/></linearGradient></defs>
        <polygon points={"0,110 " + line + " 500,110"} fill="url(#p-light)" />
        <polyline points={line} fill="none" stroke="#beaaff" strokeWidth="2" vectorEffect="non-scaling-stroke" />
        {focus && <line x1={x(cursor!)} x2={x(cursor!)} y1="0" y2="110" stroke="white" />}
      </svg>
      <input type="range" min="0" max={series.length-1} aria-label="День на графике" value={cursor ?? series.length-1}
        aria-valuetext={focus ? shortDate(focus.day) + " " + format(Number(focus[metric])) : undefined}
        onFocus={() => setCursor(series.length - 1)} onChange={e => setCursor(+e.target.value)}
        onPointerMove={e => setCursor(Math.max(0, Math.min(series.length-1, Math.round(e.nativeEvent.offsetX / e.currentTarget.clientWidth * (series.length-1)))))}
        onBlur={() => setCursor(null)} onPointerLeave={() => setCursor(null)} />
    </div> : <p className="p-empty">За этот период данных для графика пока нет</p>}
    {!!series.length && <div className="p-row p-muted"><span>{shortDate(series[0].day)}</span><span>{shortDate(series[series.length-1].day)}</span></div>}
    {analytics && <small>Доход на переход или активацию · {rub(analytics.epc)}</small>}
    {!analytics && dash.earned_delta != null && <small>{dash.earned_delta > 0 ? "+" : ""}{dash.earned_delta}% к прошлому периоду</small>}
  </article>;
}

export function Dashboard({ dash, update, telegram, onFlash }: {
  dash: Dash; update: (data: Dash) => void; telegram: boolean; onFlash: (text: string) => void;
}) {
  const [days, setDays] = useState(30);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [error, setError] = useState("");
  const [attempt, retry] = useState(0);
  const [busy, setBusy] = useState(false);
  const { balances: box, rank, offer } = dash;
  const link = dash.links?.[0];
  const funnel = analytics?.funnel;
  useEffect(() => {
    if (telegram) return;
    const controller = new AbortController();
    setError("");
    setAnalytics(null);
    partnerApi<Analytics>("/api/partners/analytics?days=" + days, {signal:controller.signal})
      .then(setAnalytics).catch(reason => { if (!controller.signal.aborted) setError(message(reason)); });
    return () => controller.abort();
  }, [telegram, days, attempt]);
  async function notify(linking: boolean) {
    if (busy) return;
    setBusy(true);
    try {
      if (linking) {
        const data = await partnerApi<{url:string}>("/api/partners/notify-link",{method:"POST"});
        window.location.assign(data.url);
      } else {
        const data = await partnerApi<{notify_sales:boolean;tg_linked:boolean}>("/api/partners/notify", {
          method:"PATCH", body:JSON.stringify({notify_sales:dash.notify_sales === false}),
        });
        update({...dash,...data});
        onFlash(data.notify_sales ? "Уведомления включены" : "Уведомления выключены");
      }
    } catch (reason) { onFlash(message(reason)); }
    finally { setBusy(false); }
  }
  const metrics = [
    [telegram ? "Переходы" : "Переходы и активации", funnel?.clicks ?? dash.funnel?.clicks],
    ["Регистрации", funnel?.starts ?? dash.funnel?.signups, funnel?.click_to_start ?? dash.funnel?.signup_rate],
    ["Покупки", funnel?.payments ?? dash.funnel?.purchases, funnel?.start_to_pay],
  ];
  return <>
    <section className="p-balance">
      <Orbit />
      <div className="p-balance-text">
        <h1 className="p-kicker">Доступно к выводу</h1>
        <strong className={Number(box?.available) >= 100000 ? "p-long" : ""}>{rub(box?.available)}</strong>
        <Link className="p-btn" to="/partners/payouts">Вывести <ArrowUpRightIcon /></Link>
      </div>
    </section>
    {dash.frozen && <p className="p-warning">Выплаты на паузе. {dash.fraud_note || "Проверяем переходы."}</p>}
    <dl className="p-facts">
      <div><dt>На удержании</dt><dd>{rub(box?.held)}</dd><small>{box?.next_hold_label || (offer?.hold_days ?? 14) + " дн."}</small></div>
      <div><dt>Выплачено</dt><dd>{rub(box?.paid)}</dd><small>За всё время</small></div>
      <div><dt>Ваша доля</dt><dd>{percent(offer)}</dd><small>Чистой выручки</small></div>
    </dl>
    {Number(box?.debt) > 0 && <p className="p-warning">Удержано за возвраты · {rub(box?.debt)}</p>}
    <section className="p-quick">
      <div><h2>Партнёрская ссылка</h2>{link && <small>{link.title}</small>}</div>
      {link && <Campaign link={link} />}
      <Link to="/partners/links" className="p-text"><PlusIcon />Создать ссылку</Link>
    </section>
    <div className="p-row p-heading">
      <h2>Статистика</h2>
      {telegram ? dash.period && <span className="p-muted">{shortDate(dash.period.start)} — {shortDate(dash.period.end)}</span>
        : <div className="p-seg">{[7,30,90].map(n => <button key={n} aria-pressed={days === n} onClick={() => setDays(n)}>{n} дн.</button>)}</div>}
    </div>
    {error ? <p role="alert">{error} <button className="p-text" onClick={() => retry(n => n+1)}>Повторить</button></p>
      : !telegram && !analytics ? <p role="status">Загружаем данные…</p>
      : <div className="p-split">
        <Chart dash={dash} analytics={analytics} key={days} />
        <article className="p-card">
          <h2>Воронка</h2>
          {metrics.map(([label, count, rate]) => <div key={label} className="p-row p-metric"><span>{label}</span>
            <b>{rate != null && <small>{rate}%</small>} {count ?? "—"}</b></div>)}
          <small>Из перехода в покупку · {funnel?.click_to_pay ?? dash.funnel?.click_to_purchase ?? 0}%</small>
        </article>
      </div>}
    {analytics && analytics.comparison.length > 0 && <details className="p-details">
      <summary>Сравнение источников за всё время</summary>
      {analytics.comparison.map(row => <article key={row.kind + row.id}>
        <b>{row.kind === "promo" ? "Код " + row.code : row.title}</b>
        <p>{row.clicks} {row.kind === "promo" ? "активаций" : "переходов"} · {row.starts} стартов · {row.payments} оплат · {row.conversion}% · {rub(row.revenue)}</p>
      </article>)}
    </details>}
    {rank && <details className="p-details">
      <summary>Уровень партнёра · {({Bronze:"Бронза",Silver:"Серебро",Gold:"Золото"} as Record<string,string>)[rank.name] || rank.name}</summary>
      <p>Учеников с покупками — {rank.paying}. {rank.next ? "До следующего уровня осталось " + rank.left + "." : "Вы достигли высшего уровня."}</p>
      <progress aria-label="Прогресс уровня" value={rank.progress} max={100} />
      {rank.badge && <p>{rank.badge}</p>}
    </details>}
    {!telegram && <details className="p-details"><summary>Уведомления в Telegram</summary>
      <div className="p-row"><button className="p-ghost" disabled={busy} onClick={() => notify(true)}>{dash.tg_linked ? "Привязать заново" : "Привязать Telegram"}</button>
      <button className="p-ghost" disabled={busy} onClick={() => notify(false)}>{dash.notify_sales === false ? "Включить уведомления" : "Выключить уведомления"}</button></div>
    </details>}
  </>;
}
