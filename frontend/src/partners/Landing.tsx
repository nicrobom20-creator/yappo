import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRightIcon } from "@phosphor-icons/react/dist/csr/ArrowUpRight";

import { PlusIcon } from "@phosphor-icons/react/dist/csr/Plus";
import { ArrowDownIcon } from "@phosphor-icons/react/dist/csr/ArrowDown";
import { Orbit } from "./Orbit";
import { miniInit, Offer, rub, percent } from "./api";

export function Landing({ offer, authed, botHref, error, onRetry }: {
  offer: Offer | null; authed: boolean; botHref: string; error: string; onRetry: () => void;
}) {
  const share = percent(offer);
  const minimum = rub(offer?.min_payout ?? 1000);
  const hold = offer?.hold_days ?? 14;
  const questions = [
    ["С каких покупок начисляется доля?", "С первой покупки Premium и всех продлений учеников, которые впервые открыли Yappo по вашей ссылке. Из оплаты сначала вычитается комиссия платёжной системы, затем начисляется ваша доля " + share + "."],
    ["Как подать заявку?", "Войдите через Telegram или создайте кабинет по почте или телефону. Укажите свой канал и размер аудитории. Статус проверки появится в кабинете."],
    ["Можно ли сделать несколько ссылок?", "Да. Заведите отдельную ссылку для каждой публикации или площадки. Каждый ученик закрепляется за первым партнёром. Покупки по своей ссылке не учитываются."],
    ["Когда можно вывести деньги?", "Начисление доступно через " + hold + " дн. Если за это время оформлен возврат, начисление отменяется. Заявки от " + minimum + " обрабатываются 1-го и 15-го числа. Способы выплаты — карта, СБП и USDT в сети TON."],
    ["Как работают промокоды?", "В кабинете с входом по почте или телефону можно создать промокод. Ученик вводит его в приложении или через /promo в боте. В зависимости от охвата канала он получит монеты, вещи для персонажа или дни Premium."],
    ["От чего зависит уровень партнёра?", "Уровни от бронзы до PRO зависят от числа учеников с покупками. В кабинете видно, сколько осталось до следующего уровня. При входе по почте или телефону также можно настроить уведомления о продажах в Telegram."],
  ];
  return <main>
    <div className="p-film">
      <Orbit story />
      <section className="p-frame p-intro" id="start">
        <div className="p-script">
          <div className="p-kicker">Партнёрская программа</div>
          <h1>Растём<br /><em>вместе.</em></h1>
          <p>Рекомендуйте Yappo и получайте <strong>{share} чистой выручки</strong> с каждой покупки и продления Premium.</p>
          {authed ? <Link className="p-btn" to="/partners/dashboard">Открыть кабинет <ArrowUpRightIcon /></Link>
            : miniInit ? <Link className="p-btn p-tg" to="/partners/telegram">Стать партнёром <ArrowUpRightIcon /></Link>
            : <a className="p-btn p-tg" href={botHref}>Стать партнёром <ArrowUpRightIcon /></a>}
          {!authed && <div className="p-register"><a href="/partners/register">Создать кабинет</a> по почте или телефону</div>}
          {error && <p role="alert">{error} <button className="p-text" onClick={onRetry}>Повторить</button></p>}
        </div>
        <div className="p-track"><a href="#how"><ArrowDownIcon /> Листайте</a><Signal /><span>01 / 03</span></div>
      </section>
      <section id="how" className="p-frame p-process">
        <div className="p-script">
          <div className="p-kicker">Как это работает</div>
          <h2>Одна ссылка.<br /><em>Все продления.</em></h2>
          <ol className="p-steps">
            <li>Расскажите о канале и своей аудитории. После одобрения заявки в кабинете появится ссылка.</li>
            <li>Поделитесь ей с подписчиками. Ученик закрепляется за вами при первом запуске Yappo.</li>
            <li>Следите за покупками и продлениями в кабинете. За каждую оплату вы получаете {share} чистой выручки.</li>
          </ol>
        </div>
        <div className="p-track"><a href="#terms"><ArrowDownIcon /> Условия</a><Signal /><span>02 / 03</span></div>
      </section>
      <section id="terms" className="p-frame p-terms">
        <div className="p-script">
          <div className="p-kicker">Условия программы</div>
          <h2>Ваша доля —<br /><em>{share}</em></h2>
          <p>Комиссия платёжной системы вычитается до расчёта вашей доли.</p>
          <a className="p-ghost" href="#calc">Рассчитать доход <ArrowDownIcon /></a>
        </div>
        <dl className="p-facts">
          <div><dt>Удержание</dt><dd>{hold} дн.</dd></div>
          <div><dt>Вывод от</dt><dd>{minimum}</dd></div>
          <div><dt>Выплаты</dt><dd>1 и 15 числа</dd></div>
        </dl>
      </section>
    </div>
    <div className="p-wrap">
    <Calculator offer={offer} />
    <section id="faq" className="p-section p-faq">
      <h2>Частые вопросы</h2>
      <div>{questions.map(([question, answer]) => <details key={question}>
        <summary>{question}<PlusIcon size={20} /></summary>
        <p>{answer}</p>
      </details>)}</div>
    </section>
    <footer><span>© Yappo</span>
      <a href={"https://t.me/" + (offer?.bot_username || "YappoLang_Bot")}>Открыть Yappo <ArrowUpRightIcon /></a>
      <a href="https://t.me/vraelstudio">Поддержка <ArrowUpRightIcon /></a>
    </footer>
  </div></main>;
}

function Calculator({ offer }: { offer: Offer | null }) {
  const [audience, setAudience] = useState(10000);
  const [rate, setRate] = useState(3);
  const [posts, setPosts] = useState(1);
  const [plan, setPlan] = useState(1);
  const month = Number(offer?.month_share);
  const year = Number(offer?.year_share);
  const clicks = Math.round(audience * posts * rate / 100);
  const students = Math.round(clicks * .7);
  const orders = Math.round(students * .06);
  const fraction = [1, .7, 0][plan];
  const income = orders * (month * fraction + year * (1 - fraction));
  let active = 0;
  const months = Array.from({length: 6}, () => {
    active = orders * fraction + active * .6;
    return active * month + orders * (1 - fraction) * year;
  });
  return <section id="calc" className="p-section p-calc">
    <div>
      <h2>Рассчитайте доход</h2>
      <label>Охват одного поста <b>{audience.toLocaleString("ru-RU")}</b>
        <input type="range" min="1000" max="200000" step="1000" value={audience} onChange={e => setAudience(+e.target.value)} />
      </label>
      <label>Постов в месяц <b>{posts}</b>
        <input type="range" min="1" max="8" value={posts} onChange={e => setPosts(+e.target.value)} />
      </label>
      <label>Доля переходов <b>{rate}%</b>
        <input type="range" min="1" max="15" value={rate} onChange={e => setRate(+e.target.value)} />
      </label>
      <div className="p-seg">{["Месяц", "Оба тарифа", "Год"].map((item, i) =>
        <button key={i} aria-pressed={i === plan} onClick={() => setPlan(i)}>{item}</button>)}</div>
    </div>
    <article className="p-card">
      <span className="p-muted">Пример за первый месяц</span>
      <output>{Number.isFinite(income) ? "≈ " + rub(income) : "—"}</output>
      <p>{clicks.toLocaleString("ru-RU")} переходов · {students.toLocaleString("ru-RU")} регистраций · {orders} покупок</p>
      <p>За полгода с продлениями ≈ {rub(months.reduce((sum, item) => item + sum, 0))}</p>
      <p className="p-muted">Это пример, доход зависит от отклика. Для расчёта взяли 70% регистраций после перехода, 6% покупок и 60% продлений месячной подписки.{plan === 1 && " Из покупок 70% — на месяц, 30% — на год."}</p>
      <small>Доля за месяц ≈ {rub(offer?.month_share)} · за год ≈ {rub(offer?.year_share)}</small>
    </article>
  </section>;
}

export function TelegramWidget({ bot }: { bot: string }) {
  useEffect(() => {
    const holder = document.getElementById("tg-login");
    if (!holder) return;
    const script = document.createElement("script");
    script.async = true;
    script.src = "https://telegram.org/js/telegram-widget.js?22";
    script.setAttribute("data-telegram-login", bot);
    script.setAttribute("data-size", "large");
    script.setAttribute("data-onauth", "onTelegramAuth(user)");
    script.setAttribute("data-request-access", "write");
    holder.appendChild(script);
    return () => holder.replaceChildren();
  }, [bot]);
  return <div id="tg-login" />;
}

function Signal() {
  const line = Array.from({length: 301}, (_,i) =>
    i + "," + (11 + (Math.sin(i*.27)*6 + Math.sin(i*.62)*3) * Math.pow(Math.sin(i*Math.PI/300),8))).join(" ");
  return <svg viewBox="0 0 300 22" preserveAspectRatio="none" aria-hidden="true">
    <polyline points={line} fill="none" stroke="currentColor" vectorEffect="non-scaling-stroke" />
  </svg>;
}
