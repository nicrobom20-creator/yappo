import { useState } from "react";
import { ArrowUpRightIcon } from "@phosphor-icons/react/dist/csr/ArrowUpRight";
import { PulseIcon } from "@phosphor-icons/react/dist/csr/Pulse";
import { CrownSimpleIcon } from "@phosphor-icons/react/dist/csr/CrownSimple";
import { GraduationCapIcon } from "@phosphor-icons/react/dist/csr/GraduationCap";
import { useRead, Page, Stats, OpenPeople, format, languages, PersonRow, Pairs } from "./shared";

type Day = { date: string; count: number };
function Activity({ days }: { days: Day[] }) {
  const [picked, set] = useState(days.length - 1);
  const max = Math.max(1, ...days.map(day => day.count));
  const day = days[picked];
  if (!day) return null;
  return <div className="adm-chart">
    <div className="adm-spread">
      <h2>Регистрации</h2>
      <span aria-live="polite">{day.date.slice(5).split("-").reverse().join(".")} · <b>+{format(day.count)}</b></span>
    </div>
    <div className="adm-bars">
      {days.map((d, i) => <button key={d.date} aria-label={d.date + ", регистраций " + d.count} aria-pressed={i === picked} onClick={() => set(i)}>
        <span>{format(d.count)}</span><i style={{ height: Math.max(2, 67 * d.count / max) }} />
        <small>{new Date(d.date).toLocaleDateString("ru-RU", {weekday: "short", timeZone: "UTC"})}</small>
      </button>)}
    </div>
  </div>;
}

export function Overview({ owner, people, stats: s }: { owner: boolean; people: OpenPeople; stats: Stats }) {
  const series = useRead<{ days: Day[] }>("/api/admin/stats/days");
  const latest = useRead<Page>(owner ? "/api/admin/directory" : "", "{}");
  const go = (key: string) => () => people(key);
  return <>
    <button className="adm-hero" disabled={!owner} onClick={go("all")}>
      <img src="/admin-orbit.webp" alt="" width="216" height="216" fetchPriority="high"/>
      <span>Всего регистраций {owner && <ArrowUpRightIcon weight="bold" />}</span>
      <strong>{format(s.users)}</strong>
      <span><b>+{format(s.new_today)}</b> сегодня <i/> <b>+{format(s.new_7d)}</b> за 7 дней</span>
    </button>
    <div className="adm-totals">
      <button disabled={!owner} onClick={go("active")}><span><PulseIcon />Учились 24 ч</span><strong>{format(s.dau)}</strong></button>
      <button disabled={!owner} onClick={go("learned")}><span><GraduationCapIcon />Прошли урок</span><strong>{s.first_lesson_percent == null ? "—" : format(s.first_lesson_percent) + "%"}</strong></button>
      <button disabled={!owner} onClick={go("premium")}><span><CrownSimpleIcon />Premium</span><strong>{format(s.premium)}</strong></button>
    </div>
    {series.state || <Activity days={series.data?.days || []} />}
    {owner && <section>
      <div className="adm-spread"><h2>Новые люди</h2><button className="adm-link" onClick={go("all")}>Все <ArrowUpRightIcon /></button></div>
      {latest.state || <div className="adm-list">
        {!latest.data?.users.length && <p className="adm-state">Здесь появятся первые регистрации.</p>}
        {latest.data?.users.slice(0, 3).map(p => <PersonRow key={p.id} person={p} onOpen={() => people("all", p.id)} />)}
      </div>}
    </section>}
    <section>
      <h2>От входа до урока</h2>
      <div className="adm-list">
        {([["all", "Регистрации", s.users], ["onboarded", "Заполнили профиль", s.onboarded],
            ["learned", "Прошли урок", s.first_lesson_users]] as const).map(([key, title, n]) =>
          <button key={key} disabled={!owner} className="adm-bar" onClick={go(key)}>
            {title}<b>{format(n)}</b><i style={{ width: (100 * n / (s.users || 1)) + "%" }}/></button>)}
      </div>
      {owner && <button className="adm-link" onClick={go("newbie")}>Без урока · {format(s.users - s.first_lesson_users)} <ArrowUpRightIcon /></button>}
    </section>
    <section>
      <h2>Учёба</h2>
      <Pairs items={[["Учились за 7 дней", s.wau], ["За 30 дней", s.mau], ["Пройдено уроков", s.completed_lessons]]}/>
      {Object.entries(s.languages).map(([code, n]) => <button key={code} className="adm-bar" disabled={!owner} onClick={() => people("all", undefined, code)}>
        {languages[code] || code}<b>{format(n)}</b><i style={{width: (100 * n / (s.users || 1)) + "%"}}/></button>)}
    </section>
    <section>
      <h2>Возвраты к учёбе</h2><p className="adm-muted">Вчера по UTC прошли урок, сцену, практику дня или новую остановку в поездке. Один человек считается один раз.</p>
      <Pairs items={Object.entries(s.retention).map(([key, d]) => [key.toUpperCase(), d.percent === null ? "Нет регистраций" : d.returned + " из " + d.cohort + " · " + format(d.percent) + "%"])}/>
    </section>
    <section>
      <h2>Каналы привлечения</h2>
      <Pairs items={[["Из Telegram", s.telegram], ["С @ником", s.with_username], ["Только почта", s.users - s.telegram]]}/>
      <p className="adm-muted">По ссылкам с меткой · регистрации / профиль / урок</p>
      {!s.campaigns.length && <p className="adm-state">Нет регистраций с меткой</p>}
      <Pairs items={s.campaigns.map(c => [c.label, [c.registered, c.onboarded, c.learned].join(" / ")])}/>
    </section>
    <section>
      <h2>Практика</h2>
      <Pairs items={[["Открыли Лондон", s.pilot.opened], ["Первая остановка", s.pilot.first], ["Завершили поездку", s.pilot.finished], ["Ответили в диалоге дня", s.pilot.daily], ["Прошли диалог дня", s.pilot.passed]]}/>
    </section>
    <p className="adm-muted">Время по UTC. Гостевые запуски без регистрации исключены.</p>
  </>;
}
