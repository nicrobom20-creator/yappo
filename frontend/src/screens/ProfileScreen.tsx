import { PacePicker } from "../components/CoursePace";
import { PromoRedeem } from "../components/PromoRedeem";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { openLegal } from "./LegalScreen";
import { Character } from "../components/Character";
import { ArrowLeft, BookOpen, Fire, GearSix, Star } from "../components/icons";
import { useApp } from "../state";
import type { Chapter, PathData } from "../types";

export function ProfileScreen() {
  const { user } = useApp();
  const navigate = useNavigate();
  const [pace, setPace] = useState<PathData["pace"]>();
  const [chapters, setChapters] = useState<Chapter[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    api<PathData>("/api/path", {signal:controller.signal}).then(data => {
      if (controller.signal.aborted) return;
      setChapters(data.chapters);
      setPace(data.pace);
    }).catch(() => undefined);
    return () => controller.abort();
  }, [user?.language]);

  if (!user) return null;
  const ratio = user.level_goal ? Math.min(100, (user.level_xp / user.level_goal) * 100) : 0;
  const london = chapters.flatMap(c => c.nodes).find(n => n.id === "en-1-story");
  const week = user.home?.week?.days || [];
  const rank = user.level >= 10 ? "Капитан" : user.level >= 7 ? "Путешественник" : user.level >= 4 ? "Гость" : "Новичок";

  return (
    <div className="profile-night journey-profile">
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
      {user.language === "en" && <PacePicker profile pace={pace} onChange={setPace}/>}
      <div className="journey-metrics">
        <div><b><Star weight="fill" color="#ffce5b"/>{user.xp}</b>Опыт</div>
        <div><b><BookOpen weight="fill" color="#7cf2bd"/>{user.home?.words || 0}</b>Слов выучено</div>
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
      <section className="glass-card">
        <div className="journey-inline"><b>Мои сувениры</b><button onClick={() => navigate("/shop")}>Гардероб →</button></div>
        <div className="souvenirs">
          {london && <button disabled={london.status === "locked"} onClick={() => navigate("/story/en-1-story")}>
            <img className={london.status === "done" ? "" : "unearned"} src="/journey/badge.webp" alt=""/>
            {london.status === "done" ? "Кафе в Лондоне" : "Пройти сцену"}
          </button>}
          <button onClick={() => document.getElementById("passport")?.scrollIntoView({block:"start"})}><img src="/journey/passport.webp" alt=""/>Паспорт</button>
          {user.language === "en" && <button onClick={() => navigate("/call?scene=takeaway")}><img src="/journey/cup.webp" alt=""/>В кофейне</button>}
        </div>
      </section>
      <div className="glass-card">
        <b>{rank} · {user.coins || 0} ★</b>
        <div className="bar"><i style={{ width: `${ratio}%`, background: "linear-gradient(90deg,#8b7cff,#6bf5a0)" }} /></div>
        <p className="fine">Опыт {user.level_xp} / {user.level_goal}</p>
      </div>
      {user.language === "en" && <Link className="nw-ghost" to="/adaptive">Практика по уровню и грамоты</Link>}
      <PromoRedeem />
      <h2 id="passport">Паспорт путешественника</h2>
      <div className="passport">
        {chapters.map((chapter) => (
          <button key={chapter.id} type="button" onClick={() => chapter.complete ? navigate(`/postcard/${chapter.city || "london"}`) : navigate("/")}>
            <img loading="lazy" src={chapter.city === "london" ? "/journey/street.webp" : `/art/${chapter.city || "london"}-720.webp`} alt="" style={{ filter: chapter.unlocked ? "none" : "grayscale(.7) brightness(.5)" }} />
            <span>{chapter.city_name || chapter.title}<br /><small>{chapter.unlocked ? `${chapter.lessons_done}/${chapter.lessons_total}` : "Закрыт"}</small></span>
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
