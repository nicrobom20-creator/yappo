import { Character } from "./Character";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { cityPhrases, italianRome } from "../lib/cityPhrases";
import { speakAloud, stopSpeech } from "../lib/speech";
import { haptic, showNotice } from "../api";
import type { WorldCity, WorldSection, WorldStop } from "../lib/world";
import type { User } from "../types";

const LAND: Record<string, string> = {
  en: "АНГЛИЯ",
  fr: "ФРАНЦИЯ",
  es: "ИСПАНИЯ",
  de: "ГЕРМАНИЯ",
  zh: "КИТАЙ",
  it: "ИТАЛИЯ",
};

export function NightMap({
  user,
  cities,
  city,
  section,
  bubble,
  onCity,
  onSection,
  onStart,
  onAmbient,
}: {
  user: User;
  cities: WorldCity[];
  city?: WorldCity;
  section: WorldSection | null;
  bubble: string;
  onCity: (city: WorldCity) => void;
  onSection: (id: string) => void;
  onStart: (stop: WorldStop) => void;
  onAmbient: () => void;
}) {
  const navigate = useNavigate();
  const [shieldOpen, setShieldOpen] = useState(Boolean(user.home?.shield?.open));
  const artKey = city?.def.key || "london";
  const [broken, setBroken] = useState("");
  const art = broken === artKey ? "/art/london-720.webp" : `/art/${artKey}-720.webp`;
  const limit = user.usage?.lessons_limit;
  const used = user.usage?.lessons || 0;
  const left = limit == null ? null : Math.max(0, limit - used);
  const done = section?.doneStops.slice(-3) || [];
  const current = section?.current || null;
  const locked = section?.locked[0];
  const ratio = section && section.total > 0 ? Math.round((section.done / section.total) * 100) : 0;
  const card = artKey === "rome" && user.language === "it" ? italianRome : cityPhrases[artKey];
  const land = card?.[0].toUpperCase() || LAND[user.language] || user.language_name;
  const [now, setNow] = useState(Date.now);
  const cityTab = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    const tab = cityTab.current;
    const strip = tab?.parentElement;
    if (tab && strip) strip.scrollLeft = tab.offsetLeft - (strip.clientWidth - tab.offsetWidth) / 2;
    return () => stopSpeech();
  }, [artKey]);
  let time = "";
  try {
    if (card && city) time = new Intl.DateTimeFormat("ru-RU", {timeZone:city.def.tz, hour:"2-digit", minute:"2-digit"}).format(now);
  } catch { /* Older WebViews may not ship all time zones. */ }

  return (
    <div className="nw" onPointerDown={onAmbient}>
      <img
        className="nw-bg"
        src={art}
        alt=""
        onError={() => setBroken(artKey)}
      />
      <div className="nw-shade" />
      <header className="nw-top">
        <div className="nw-brand">
          <img src="/mascots/parrot-idle.webp" alt="" />
          <b>Yappo</b>
        </div>
        <button type="button" className="nw-pill" onClick={() => navigate("/games")}>Игры</button>
        <span className="nw-pill">★ {user.coins || 0}</span>
        <span className="nw-pill">🔥 {user.streak}</span>
      </header>
      <div className="nw-city">
        <p>{land}{time && ` · ${time}`} · РАЗДЕЛ {section?.index || 1}</p>
        <h1>{city?.def.name || section?.cityName || "Город"}</h1>
        <div className="nw-meter">
          <span className="nw-track"><i style={{ width: `${ratio}%` }} /></span>
          <span>{section ? `${section.done} / ${section.total} тем` : ""}</span>
        </div>
      </div>
      {cities.length > 1 && (
        <div className="nw-cities">
          {cities.map((item) => (
            <button
              key={item.def.key}
              ref={item.def.key === city?.def.key ? cityTab : undefined}
              aria-pressed={item.def.key === city?.def.key}
              type="button"
              className={item.def.key === city?.def.key ? "is-on" : ""}
              onClick={() => {
                onCity(item);
              }}
            >
              {item.state === "locked" ? "Секрет" : item.def.name}{item.total > 0 && item.done === item.total ? " ✓" : ""}
            </button>
          ))}
        </div>
      )}
      {section && city && city.chapters.length > 1 && (
        <label className="nw-sections">
          Раздел
          <select aria-label="Раздел" value={section.id} onChange={(event) => onSection(event.target.value)}>
            {city.chapters.map((item) => (
              <option key={item.id} value={item.id}>{item.index} · {item.title}</option>
            ))}
          </select>
        </label>
      )}
      <div className="nw-guide">
        <ol className="nw-path">
          {done.map((stop, index) => (
            <li key={stop.id} className={index % 2 ? "is-right" : ""}>
              <button type="button" onClick={() => onStart(stop)}>✓ {stop.title}</button>
            </li>
          ))}
        </ol>
        <Character outfits={user?.outfits} className="nw-parrot aspect-square" mascot={user.mascot || "parrot"} pose="wave" />
        <p className="nw-bubble">{bubble}</p>
      </div>
      {city?.state === "locked" ? (
        <article className="nw-now">
          <p>СЕКРЕТНЫЙ ГОРОД</p>
          <h2>{city.def.name}</h2>
          <button type="button" className="nw-go" onClick={() => navigate("/premium")}>Открыть с Premium</button>
        </article>
      ) : current ? (
        <article className="nw-now">
          <div>
            <p>{"story" === current.kind ? "СЦЕНА" : "УРОК"} {current.lessonNumber} · СЕЙЧАС</p>
            <h2>{current.title}</h2>
          </div>
          <b>+{current.xp} XP</b>
          <button type="button" className="nw-go" onClick={() => onStart(current)}>{current.kind === "story" ? "Начать сцену" : "Начать урок"}</button>
        </article>
      ) : section?.complete ? (
        <article className="nw-now">
          <p>{city && city.done === city.total ? "ГОРОД ПРОЙДЕН" : "РАЗДЕЛ ПРОЙДЕН"}</p>
          <h2>{section.cityName}</h2>
          <button type="button" className="nw-go" onClick={() => navigate(`/postcard/${section.cityKey}`)}>Открытка</button>
        </article>
      ) : null}
      <p className="nw-free">
        {left == null ? "Premium: уроки без лимита" : `Сегодня бесплатно: осталось ${left} из ${limit} уроков`}
      </p>
      {card && city?.state === "open" && <details className="nw-local" key={artKey}>
        <summary>Фраза города · {card[1]}</summary>
        <img className="nw-panorama" alt={`Панорама · ${city.def.name}`} src={art} />
        <button type="button" onClick={() => void speakAloud(card[2], user.language)}>▶ {card[2]}</button>
        <p>{card[3]}</p>
        <button type="button" onClick={() => navigate("/shop?pin=" + artKey)}>
          {city.chapters.some(c => c.complete) ? "Значок открыт · примерить" : "Значок за раздел · посмотреть"}
        </button>
      </details>}
      <button type="button" className="nw-boss" onClick={() => navigate("/daily")}>
        <span><b>Практика дня</b><small>4 задания без расхода уроков</small></span><em>2 мин</em>
      </button>
      {section && (
        <button type="button" className="nw-boss" onClick={() => navigate("/quests")}>
          <span>
            <b>{section.rewardTitle}</b>
            <small>{section.title}</small>
          </span>
          <em>+{section.rewardXp} XP</em>
        </button>
      )}
      {locked && (
        <button
          type="button"
          className="nw-lock"
          onClick={() => {
            haptic("light");
            showNotice(current ? `Сначала пройди «${current.title}»` : "Сначала пройди предыдущие разделы.");
          }}
        >
          {locked.title}
        </button>
      )}
      <div className="nw-links">
        <button type="button" onClick={() => navigate("/shop")}>Гардероб</button>
        <button type="button" onClick={() => navigate("/pet")}>Дом Яппо</button>
        <button type="button" onClick={() => navigate("/mistakes")}>Мои ошибки</button>
        <button type="button" onClick={() => navigate("/gift")}>Подарок</button>
      </div>
      {shieldOpen && user.home?.shield?.open && (
        <div className="nw-sheet" role="dialog" aria-label="Занятие на сегодня">
          <p className="nw-sheet-fire">🔥</p>
          <h2>Есть пара минут для практики?</h2>
          <p>Можно пройти короткий урок или вернуться в другой день.</p>
          <button type="button" className="nw-go" onClick={() => navigate("/rescue")}>
            Быстрый урок <small>2 минуты · бесплатно</small>
          </button>
          <button type="button" className="nw-gold" onClick={() => navigate("/rescue")}>
            Щит серии <small>{user.home.shield.free_left ? "в Premium" : `${user.home.shield.cost} ★`}</small>
          </button>
          <button type="button" className="nw-later" onClick={() => setShieldOpen(false)}>Не сейчас</button>
        </div>
      )}
    </div>
  );
}
