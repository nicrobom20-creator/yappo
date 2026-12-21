import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { openLegal } from "./LegalScreen";
import { useApp } from "../state";
import type { Chapter, PathData } from "../types";

const LEVEL_NAME: Record<string, string> = {
  start: "A1",
  words: "A1",
  base: "A2",
  talk: "A2",
  confident: "B1",
};

export function ProfileScreen() {
  const { user } = useApp();
  const navigate = useNavigate();
  const [chapters, setChapters] = useState<Chapter[]>([]);

  useEffect(() => {
    api<PathData>("/api/path").then((data) => setChapters(data.chapters)).catch(() => undefined);
  }, [user?.language]);

  if (!user) return null;
  const ratio = user.level_goal ? Math.min(100, (user.level_xp / user.level_goal) * 100) : 0;
  const ring = 264 - (264 * ratio) / 100;
  const week = user.home?.week?.days || [];
  const cefr = LEVEL_NAME[user.english_level] || (user.level >= 7 ? "A2" : "A1");
  const rank = user.level >= 10 ? "Капитан" : user.level >= 7 ? "Путешественник" : user.level >= 4 ? "Гость" : "Новичок";

  return (
    <div className="profile-night">
      <header className="screen-top">
        <h1 className="screen-title">Профиль</h1>
        <button type="button" className="nw-icon" style={{ marginLeft: "auto" }} onClick={() => navigate("/settings")} aria-label="Настройки">⚙</button>
      </header>
      <div className="glass-card" style={{ marginTop: 16, display: "flex", gap: 14, alignItems: "center" }}>
        <div style={{ position: "relative", width: 92, height: 92 }}>
          <svg width="92" height="92" viewBox="0 0 92 92" aria-hidden>
            <circle cx="46" cy="46" r="42" fill="none" stroke="rgba(255,255,255,.12)" strokeWidth="6" />
            <circle cx="46" cy="46" r="42" fill="none" stroke="#6bf5a0" strokeWidth="6" strokeLinecap="round" strokeDasharray="264" strokeDashoffset={ring} transform="rotate(-90 46 46)" />
          </svg>
          <img src="/mascots/parrot-idle.webp" alt="" style={{ position: "absolute", width: 58, left: 17, top: 16 }} />
          <b style={{ position: "absolute", right: -4, bottom: -2, background: "#ffc94a", color: "#3a2400", borderRadius: 10, padding: "2px 6px", fontSize: 12 }}>Ур. {user.level}</b>
        </div>
        <div style={{ flex: 1 }}>
          <h2 style={{ margin: 0 }}>{user.name}</h2>
          <p className="fine">Уровень {cefr} · «{rank}»</p>
          <div className="bar"><i style={{ width: `${ratio}%`, background: "linear-gradient(90deg,#8b7cff,#6bf5a0)" }} /></div>
          <p className="fine">Опыт {user.level_xp} / {user.level_goal}</p>
        </div>
      </div>
      <div className="profile-grid" style={{ marginTop: 12 }}>
        <div className="stat"><div>🔥</div><b>{user.streak}</b><div className="fine">Серия дней</div></div>
        <div className="stat"><div>★</div><b>{user.coins || 0}</b><div className="fine">Звёзды</div></div>
        <div className="stat"><div>📚</div><b>{user.home?.words || 0}</b><div className="fine">Слов выучено</div></div>
      </div>
      <div className="glass-card" style={{ marginTop: 12 }}>
        <div style={{ display: "flex", justifyContent: "space-between" }}><b>Эта неделя</b><span className="fine">{user.home?.week?.done || 0} из 7 дней</span></div>
        <div className="week">
          {(week.length ? week : ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"].map((label) => ({ label, done: false, today: false }))).map((day) => (
            <div key={day.label} className={`week-day ${day.done ? "is-on" : ""}`}><i>{day.done ? "✓" : ""}</i>{day.label}</div>
          ))}
        </div>
      </div>
      <h2>Паспорт путешественника</h2>
      <div className="passport">
        {chapters.map((chapter) => (
          <button key={chapter.id} type="button" onClick={() => chapter.complete && navigate(`/postcard/${chapter.city || "london"}`)}>
            <img src={`/art/${chapter.city || "london"}-720.webp`} alt="" style={{ filter: chapter.unlocked ? "none" : "grayscale(.7) brightness(.5)" }} />
            <span>{chapter.city_name || chapter.title}<br /><small>{chapter.unlocked ? `${chapter.lessons_done}/${chapter.lessons_total}` : "Закрыт"}</small></span>
          </button>
        ))}
      </div>
      <button type="button" className="nw-ghost" onClick={() => navigate(user.premium ? "/subscription" : "/premium")}>
        <span>Yappo Premium<br /><small className="fine">{user.premium ? "Подписка активна" : "Без лимитов · от 199 ₽ в месяц"}</small></span>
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
