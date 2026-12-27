import { CityAir } from "../components/CityAir";
import { useMinimal } from "../lib/presentation";
import { shortCount } from "../lib/routeArt";
import "./profile.css";
import { PacePicker } from "../components/CoursePace";
import { PromoRedeem } from "../components/PromoRedeem";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { openLegal } from "./LegalScreen";
import { Character } from "../components/Character";
import { ArrowLeft, BookOpen, Coins, Fire, GearSix, Star } from "../components/icons";
import { useApp } from "../state";
import type { Chapter, PathData } from "../types";

export function ProfileScreen() {
  const { user } = useApp();
  const navigate = useNavigate();
  const minimal = useMinimal();
  const [attempt, retry] = useState(0);
  const [failed, setFailed] = useState(false);
  const [pace, setPace] = useState<PathData["pace"]>();
  const [chapters, setChapters] = useState<Chapter[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    setFailed(false);
    api<PathData>("/api/path", {signal:controller.signal}).then(data => {
      if (controller.signal.aborted) return;
      setChapters(data.chapters);
      setPace(data.pace);
    }).catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [user?.language,attempt]);

  if (!user) return null;
  const ratio = user.level_goal ? Math.min(100, (user.level_xp / user.level_goal) * 100) : 0;
  const london = chapters.flatMap(c => c.nodes).find(n => n.id === "en-1-story");
  const week = user.home?.week?.days || [];
  const rank = user.level >= 10 ? "Капитан" : user.level >= 7 ? "Путешественник" : user.level >= 4 ? "Гость" : "Новичок";

  return (
    <div className="profile-night journey-profile">
      {!minimal && <div className="profile-sky"><CityAir/></div>}
      <header className="journey-header">
        <button type="button" className="journey-round" onClick={() => navigate("/")} aria-label="На карту"><ArrowLeft size={20}/></button>
        <h1>Профиль</h1>
        <button type="button" className="journey-round" onClick={() => navigate("/settings")} aria-label="Настройки"><GearSix size={20}/></button>
      </header>
      <div className="journey-identity">
        <div className="journey-portrait">
          <Character studio outfits={user.outfits} mascot={user.mascot || "parrot"} pose="wave" className="h-full w-full" />
        </div>
        <div><h2>{user.name}</h2>
          <p>{user.language_name}</p>
          <b>★ Игровой уровень {user.level}</b>
        </div>
      </div>
      {failed && <button className="nw-ghost" onClick={() => retry(attempt+1)}>Загрузить данные курса ещё раз</button>}
      {user.language === "en" && <PacePicker profile pace={pace} onChange={setPace}/>}
      <div className="journey-metrics">
        <div><b title={String(user.xp)}><Star weight="fill" color="#ffce5b"/>{shortCount(user.xp)}</b>Опыт</div>
        <div><b><BookOpen weight="fill" color="#7cf2bd"/>{user.home?.words || 0}</b>В словаре</div>
        <div><b><Fire weight="fill" color="#ff8563"/>{user.streak}</b>Серия дней</div>
      </div>
      <div className="glass-card" style={{ marginTop: 12 }}>
        <div style={{ display: "flex", justifyContent: "space-between" }}><b>Моя неделя</b><span className="fine">{user.home?.week?.done || 0} из 7 дней</span></div>
        <div className="week">
          {(week.length ? week : ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"].map((label) => ({ label, done: false, today: false }))).map((day) => (
            <div key={day.label} className={`week-day ${day.done ? "is-on" : ""} ${day.today ? "today" : ""}`}><i>{day.done ? "✓" : ""}</i>{day.label}</div>
          ))}
        </div>
        <button className="journal-door" onClick={()=>navigate("/journal")}>Дневник и рекомендации <span>→</span></button>
      </div>
      <section className="glass-card souvenir-group">
        <div className="journey-inline"><b>Мои сувениры</b><button onClick={() => navigate("/shop")}>Гардероб →</button></div>
        <div className="souvenirs">
          {london && <button disabled={london.status === "locked"} onClick={() => navigate("/story/en-1-story")}>
            <img className={london.status === "done" ? "" : "unearned"} src="/journey/coffee.webp" alt=""/>
            {london.status === "done" ? "Кафе в Лондоне" : "Пройти сцену"}
          </button>}
          <button onClick={() => document.getElementById("passport")?.scrollIntoView({block:"start"})}><img src="/journey/passport.webp" alt=""/>Паспорт</button>
          {user.language === "en" && <button onClick={() => navigate("/call?scene=takeaway")}><img src="/journey/cup.webp" alt=""/>В кофейне</button>}
        </div>
      </section>
      <div className="glass-card">
        <b>{rank} · <Coins aria-label="Монеты" size={18} weight="fill" color="#ffce5b" style={{display:"inline-block", verticalAlign:"-3px"}}/> {(user.coins || 0).toLocaleString("ru-RU")}</b>
        <div className="bar"><i style={{ width: `${ratio}%`, background: "linear-gradient(90deg,#8b7cff,#6bf5a0)" }} /></div>
        <p className="fine">Опыт {user.level_xp} / {user.level_goal}</p>
      </div>
      {user.language === "en" && <Link className="nw-ghost" to="/adaptive">Практика по уровню и грамоты</Link>}
      <PromoRedeem compact={minimal}/>
      <h2 id="passport">Паспорт путешественника</h2>
      {user.language === "en" && <button className="journal-door" type="button" onClick={()=>navigate("/trip", {state:{origin:"profile"}})}>
        Лондон · штампы {user.passport?.stamps ?? 0} из 3 <span>→</span>
      </button>}
      <div className="passport">
        {chapters.map((chapter) => (
          <button key={chapter.id} type="button" onClick={() => chapter.complete ? navigate(`/postcard/${chapter.city || "london"}`) : navigate("/",{state:{section:chapter.id}})}>
            {!minimal && <img loading="lazy" src={chapter.city === "london" ? "/journey/street.webp" : `/art/${chapter.city || "london"}-720.webp`} alt="" style={{ filter: chapter.unlocked ? "none" : "grayscale(.7) brightness(.5)" }} />}
            <span>{minimal ? chapter.title : chapter.city_name || chapter.title}<br /><small>{chapter.unlocked ? `${chapter.lessons_done}/${chapter.lessons_total}` : "Закрыт"}</small></span>
          </button>
        ))}
      </div>
      <button type="button" className="nw-ghost" onClick={() => navigate(user.premium ? "/subscription" : "/premium")}>
        <span>Yappo Premium<br /><small className="fine">{user.premium ? "Подписка активна" : "Возможности и тарифы"}</small></span>
      </button>
      <div className="profile-grid" style={{ marginTop: 12 }}>
        <Link className="nw-ghost" to="/shop">Гардероб</Link>
        <Link className="nw-ghost" to="/words">Слова</Link>
        <Link className="nw-ghost" to="/pet">Дом Яппо</Link>
        <Link className="nw-ghost" to="/mistakes">Ошибки</Link>
        <Link className="nw-ghost" to="/gift">Подарок</Link>
        <Link className="nw-ghost" to="/friends">Друзья</Link>
        <Link className="nw-ghost" to="/league">Лига</Link>
        <Link className="nw-ghost" to="/duel">Дуэль</Link>
        <Link className="nw-ghost" to="/chest">Сундук</Link>
      </div>
      {user.access && <Link className="nw-go" to="/admin">Админ-панель</Link>}
      <p className="fine">
        <button type="button" onClick={() => openLegal("/terms")}>Условия</button>
        {" · "}
        <button type="button" onClick={() => openLegal("/privacy")}>Конфиденциальность</button>
        {" · "}
        <button type="button" onClick={() => openLegal("/support")}>Поддержка</button>
      </p>
    </div>
  );
}
