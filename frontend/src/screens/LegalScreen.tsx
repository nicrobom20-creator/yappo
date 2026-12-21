import { useEffect, useState, type ReactNode } from "react";
import { api } from "../api";

const SUPPORT = "https://t.me/vraelstudio";
const STAR_MONTH = 150;
const STAR_YEAR = 1500;
const RUB_MONTH = 199;
const RUB_YEAR = 1999;

function useOffer() {
  const [offer, setOffer] = useState({
    starsMonth: STAR_MONTH,
    starsYear: STAR_YEAR,
    rubMonth: RUB_MONTH,
    rubYear: RUB_YEAR,
  });
  useEffect(() => {
    let stopped = false;
    api<{ stars?: { month?: number; year?: number }; prices?: { month?: string; year?: string } }>("/api/public")
      .then((data) => {
        if (stopped) return;
        const rubMonth = Math.round(Number(data.prices?.month));
        const rubYear = Math.round(Number(data.prices?.year));
        const starsMonth = Number(data.stars?.month);
        const starsYear = Number(data.stars?.year);
        setOffer({
          starsMonth: Number.isFinite(starsMonth) && starsMonth > 0 ? starsMonth : STAR_MONTH,
          starsYear: Number.isFinite(starsYear) && starsYear > 0 ? starsYear : STAR_YEAR,
          rubMonth: Number.isFinite(rubMonth) && rubMonth > 0 ? rubMonth : RUB_MONTH,
          rubYear: Number.isFinite(rubYear) && rubYear > 0 ? rubYear : RUB_YEAR,
        });
      })
      .catch(() => undefined);
    return () => {
      stopped = true;
    };
  }, []);
  return offer;
}

export function PrivacyPage() {
  return (
    <LegalShell title="Политика конфиденциальности">
      <p>Редакция от 18 ноября 2026 года. Оператор — Даниил Мешихин. Сервис — бот @YappoLang_Bot и Mini App Yappo.</p>
      <Section title="1. Общие положения">
        <p>Политика объясняет, какие данные собирает Yappo, зачем и как долго они хранятся. Пользуясь ботом или Mini App, ты подтверждаешь, что прочитал её. Если условия не подходят — просто не пользуйся сервисом.</p>
        <p>Обработка идёт по этой Политике и применимому законодательству.</p>
      </Section>
      <Section title="2. Какие данные обрабатываются">
        <ul>
          <li>идентификатор Telegram, имя пользователя и имя, которые передаёт Telegram;</li>
          <li>выбранный язык, спутник, цель и время напоминания, часовой пояс;</li>
          <li>прогресс: пройденные сцены и испытания, опыт, серия;</li>
          <li>сообщения, которые ты отправляешь собеседнику в чате, чтобы ответить и подсказать;</li>
          <li>голос: запись уходит на распознавание произношения и сразу после расшифровки не хранится;</li>
          <li>адрес электронной почты, если ты сам его указал при входе по почте;</li>
          <li>возрастная группа и факт согласия с условиями, политикой и обработкой голоса;</li>
          <li>статус платежа, который сообщает RollyPay или Telegram Stars: заказ, сумма, тариф, оплачен или нет.</li>
        </ul>
        <p>Номер карты, срок действия и код Yappo не получает и не хранит. Карту обрабатывает RollyPay.</p>
      </Section>
      <Section title="3. Зачем">
        <p>Чтобы открыть обучение, помнить прогресс, присылать напоминание, отвечать в чате, открывать Premium после оплаты и отвечать на обращение в поддержку. Ещё — чтобы защищать сервис от злоупотреблений и выполнять требования закона.</p>
      </Section>
      <Section title="4. Кому передаются">
        <p>Данные не продаются. Платёжный статус приходит от RollyPay или Telegram. Текст урока и запись речи для расшифровки обрабатывает Google Gemini: речь уходит туда, чтобы вернуть текст, и у нас не остаётся. Госорганам — только когда этого требует закон.</p>
      </Section>
      <Section title="5. Хранение и удаление">
        <p>Данные хранятся, пока ты пользуешься Yappo и пока они нужны для этих целей, либо пока закон требует их держать. По запросу в поддержку @vraelstudio аккаунт и связанные данные удаляются, если хранение больше не обязательно по закону.</p>
      </Section>
      <Section title="6. Контакты">
        <p>Поддержка: <a href={SUPPORT}>@vraelstudio</a>.</p>
      </Section>
    </LegalShell>
  );
}

export function TermsPage() {
  const { starsMonth, starsYear, rubMonth, rubYear } = useOffer();
  return (
    <LegalShell title="Пользовательское соглашение">
      <p>Публичная оферта. Редакция от 18 ноября 2026 года. Исполнитель — Даниил Мешихин. Заказчик — пользователь бота и Mini App.</p>
      <Section title="1. О чём договор">
        <p>Yappo — это Telegram-бот @YappoLang_Bot и Mini App для изучения языка: сцены, испытания и разговор. Открывая бота, пользуясь приложением или оплачивая Premium, ты принимаешь эти условия. Если не согласен — не пользуйся сервисом.</p>
      </Section>
      <Section title="2. Что входит">
        <p>
          Бесплатно: 3 урока и 5 сообщений ИИ-собеседнику в день. Новый аккаунт может один раз открыть 3 дня Premium без карты и без продления. Premium снимает эти дневные лимиты. Основной способ оплаты — Telegram Stars. Месяц — {starsMonth} Stars за 30 дней: подписка Telegram Stars, она продлевается сама каждые 30 дней. Отменить можно в любой момент в Telegram: Settings → My Stars / subscriptions. Оплаченный срок при отмене не сгорает. Год — {starsYear} Stars за 365 дней: разовый платёж без автопродления. Карта или СБП через RollyPay остаются запасным разовым платежом без автопродления: {rubMonth} ₽ за 30 дней или {rubYear} ₽ за 365 дней. Полный список тарифов — на странице <a href="/pricing">«Тарифы»</a>.
        </p>
      </Section>
      <Section title="3. Доступ">
        <p>После подтверждённой оплаты Premium открывается на оплаченный срок. Интернет и Telegram ты обеспечиваешь сам. Сервис может ненадолго останавливаться на обновление.</p>
      </Section>
      <Section title="4. Возврат">
        <p>Если Stars или деньги списались, а Premium не открылся из-за сбоя, напиши в /paysupport: доступ откроют или платёж вернут. Если доступ уже был и сервис работал, оплата за начатый период не возвращается, кроме случаев, когда возврат прямо требует закон.</p>
      </Section>
      <Section title="5. Как пользоваться">
        <p>Нельзя ломать сервис, обходить оплату, рассылать спам и нарушать закон. Материалы уроков нельзя перепродавать. Оплата не передаёт тебе права на тексты и программу Yappo.</p>
      </Section>
      <Section title="6. Ответственность">
        <p>Yappo помогает практиковать язык и не обещает конкретный уровень или экзамен. За сбои Telegram, банка или связи исполнитель отвечает в пределах, которые оставляет закон.</p>
      </Section>
      <Section title="7. Контакты">
        <p>Поддержка: <a href={SUPPORT}>@vraelstudio</a>. Политика конфиденциальности опубликована рядом, на странице «Политика».</p>
      </Section>
    </LegalShell>
  );
}

function LegalShell({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="mx-auto min-h-dvh max-w-[720px] bg-ink px-5 py-8 text-cream">
      <p className="text-xs uppercase tracking-[0.16em] text-gold2">Yappo</p>
      <h1 className="mt-2 font-display text-4xl leading-tight">{title}</h1>
      <article className="mt-6 space-y-4 text-sm leading-relaxed text-cream/85 [&_a]:text-gold2 [&_a]:underline [&_h2]:mt-6 [&_h2]:font-display [&_h2]:text-2xl [&_h2]:text-cream [&_ul]:list-disc [&_ul]:space-y-1 [&_ul]:pl-5">
        {children}
      </article>
      <LegalFooter />
    </main>
  );
}

export function PricingPage() {
  const { starsMonth, starsYear, rubMonth, rubYear } = useOffer();
  const full = starsMonth * 12;
  const save = full && starsYear ? Math.max(0, Math.round((1 - starsYear / full) * 100)) : 0;
  return (
    <LegalShell title="Тарифы">
      <p>Цены сервиса Yappo. Бот @YappoLang_Bot и Mini App. Premium оплачивается в первую очередь звёздами Telegram. Месяц в Stars продлевается сам. Год в Stars, а также карта и СБП — разовые платежи без автопродления.</p>
      <Section title="Бесплатно — 0 ₽">
        <ul>
          <li>3 урока в день;</li>
          <li>5 сообщений AI-собеседнику в день;</li>
          <li>все 5 языков, карта и персонажи.</li>
        </ul>
      </Section>
      <Section title={`Yappo Premium на месяц — ${starsMonth} Stars за 30 дней`}>
        <ul>
          <li>подписка Telegram Stars, продлевается сама каждые 30 дней;</li>
          <li>отмена в любой момент: Settings → My Stars / subscriptions. Оплаченный срок не сгорает;</li>
          <li>безлимитные уроки и AI-собеседник;</li>
          <li>все квесты и сюжет, без дневных ограничений.</li>
        </ul>
      </Section>
      <Section title={`Yappo Premium на год — ${starsYear} Stars за 365 дней`}>
        <p>
          Разовый платёж без автопродления.
          {save > 0 ? ` Выгоднее примерно на ${save}% по сравнению с двенадцатью месяцами по ${starsMonth} Stars.` : ""}
        </p>
        <ul>
          <li>безлимитные уроки и AI-собеседник;</li>
          <li>все квесты и сюжет, без дневных ограничений.</li>
        </ul>
      </Section>
      <Section title="Как оплатить">
        <p>
          Основной способ — Telegram Stars: {starsMonth} Stars за 30 дней (подписка, продлевается каждые 30 дней, отмена в Telegram: Settings → My Stars / subscriptions) или {starsYear} Stars за 365 дней (разовый платёж без автопродления). Доступ открывается сразу после оплаты.
        </p>
        <p>
          Карта или СБП через RollyPay — запасной разовый платёж без автопродления: {rubMonth} ₽ за 30 дней или {rubYear} ₽ за 365 дней. Номер карты Yappo не хранит.
        </p>
        <p>
          Возврат и вопросы — команда /paysupport в боте и поддержка <a href={SUPPORT}>@vraelstudio</a>. Условия — в <a href="/terms">пользовательском соглашении</a> и <a href="/privacy">политике конфиденциальности</a>.
        </p>
      </Section>
    </LegalShell>
  );
}

export function LegalFooter() {
  return (
    <nav className="mt-10 flex flex-wrap items-center gap-x-2 gap-y-2 border-t border-white/10 pt-4 text-xs text-gold2 [&_a]:underline">
      <a href="/pricing">Тарифы</a>
      <span aria-hidden>·</span>
      <a href="/terms">Соглашение</a>
      <span aria-hidden>·</span>
      <a href="/privacy">Политика</a>
      <span aria-hidden>·</span>
      <a href={SUPPORT}>Поддержка</a>
    </nav>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export function openLegal(path: string) {
  const url = `${window.location.origin}${path}`;
  if (window.Telegram?.WebApp?.openLink) {
    window.Telegram.WebApp.openLink(url);
    return;
  }
  window.open(url, "_blank", "noopener");
}

export function ConsentLine() {
  return (
    <p className="mt-3 text-center text-[11px] leading-relaxed text-cream/70">
      Нажимая «Оплатить», ты принимаешь{" "}
      <button type="button" className="text-gold2 underline" onClick={() => openLegal("/terms")}>
        Пользовательское соглашение
      </button>{" "}
      и{" "}
      <button type="button" className="text-gold2 underline" onClick={() => openLegal("/privacy")}>
        Политику конфиденциальности
      </button>
      .
    </p>
  );
}
