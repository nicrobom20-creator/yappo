import { usePracticeSession } from "../lib/conversation";
import { useEffect, useState } from "react";
import { haptic } from "../api";
import { NavLink, useLocation } from "react-router-dom";
import { ArrowLeft, ChatCircleDots, Fire, MapTrifold, Phone, ShieldCheck, SpeakerHigh, SpeakerSlash, Star, User as UserGlyph } from "./icons";
import { isMuted, setMuted } from "../lib/sound";

const ITEMS = [
  { to: "/", label: "Мир", icon: MapTrifold },
  { to: "/quests", label: "Задания", icon: ShieldCheck },
  { to: "/chat", label: "Разговор", icon: ChatCircleDots },
  { to: "/call", label: "Звонок", icon: Phone },
  { to: "/profile", label: "Профиль", icon: UserGlyph },
];

export function MuteButton() {
  const [muted, setState] = useState(isMuted);
  useEffect(() => {
    const sync = () => setState(isMuted());
    window.addEventListener("yappo-sound", sync);
    return () => window.removeEventListener("yappo-sound", sync);
  }, []);
  return (
    <button
      type="button"
      className="flat-pill is-icon"
      aria-label={muted ? "Включить звук" : "Выключить звук"}
      onClick={() => {
        const next = !muted;
        setMuted(next);
      }}
    >
      {muted ? <SpeakerSlash size={18} weight="bold" /> : <SpeakerHigh size={18} weight="bold" />}
    </button>
  );
}

export function GoalRing({
  value,
  goal,
  size = 36,
  tone = "gold",
  complete = false,
}: {
  value: number;
  goal: number;
  size?: number;
  tone?: "gold" | "green";
  complete?: boolean;
}) {
  const ratio = goal > 0 ? Math.min(1, value / goal) : 0;
  const radius = 14;
  const length = 2 * Math.PI * radius;
  const color = complete || tone === "gold" ? "#FFC22E" : "#79D13C";
  const label = complete
    ? `Цель дня выполнена, ${value} из ${goal} минут`
    : `Цель дня ${value} из ${goal} минут`;
  return (
    <svg width={size} height={size} viewBox="0 0 36 36" aria-label={label}>
      <circle cx="18" cy="18" r={radius} stroke="#ECE4CC" strokeWidth="4" fill="none" />
      <circle
        cx="18"
        cy="18"
        r={radius}
        stroke={color}
        strokeWidth="4"
        fill="none"
        strokeDasharray={`${length * ratio} ${length}`}
        strokeLinecap="round"
        transform="rotate(-90 18 18)"
      />
      {complete && (
        <path
          d="M12.2 18.1l3.2 3.2 8-8.2"
          stroke={color}
          strokeWidth="2.2"
          fill="none"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      )}
    </svg>
  );
}

export function DailyGoalChip({ minutes, goal }: { minutes: number; goal: number }) {
  if (goal <= 0) return null;
  const done = minutes >= goal;
  return (
    <div className="world-goal">
      <GoalRing value={minutes} goal={goal} size={28} tone={done ? "gold" : "green"} complete={done} />
      <span className="world-goal-copy">
        <span className="world-goal-label">Цель дня</span>
        <span className={done ? "world-goal-done" : undefined}>{done ? "Выполнена" : `${minutes} / ${goal} мин`}</span>
      </span>
    </div>
  );
}

/** Segmented daily-goal bar used in the flat header. */
export function GoalStrip({ minutes, goal }: { minutes: number; goal: number }) {
  if (goal <= 0) return null;
  const done = minutes >= goal;
  const ratio = Math.min(1, minutes / goal);
  return (
    <div className={`goal-strip ${done ? "is-done" : ""}`} aria-label={done ? `Цель дня выполнена, ${minutes} из ${goal} минут` : `Цель дня ${minutes} из ${goal} минут`}>
      <span className="goal-strip-copy">
        <span>Цель дня</span>
        <b>{done ? "Выполнена" : `${minutes} / ${goal} мин`}</b>
      </span>
      <span className="goal-strip-bar" aria-hidden>
        {minutes > 0 && <i style={{ width: `${Math.max(ratio * 100, 8)}%` }} />}
      </span>
    </div>
  );
}

export function BottomNav() {
  const { pathname, search } = useLocation();
  const session = usePracticeSession();
  const scene = (pathname === "/chat" && new URLSearchParams(search).get("scene")) || session.lastScene;
  return (
    <nav className="flat-nav" aria-label="Основное меню">
      {ITEMS.map((item) => (
        <NavLink
          key={item.to}
          to={scene && (item.to === "/call" || item.to === "/chat") ? item.to + "?scene=" + encodeURIComponent(scene) : item.to}
          onClick={() => haptic("select")}
          end={item.to === "/"}
          className={({ isActive }) => `flat-tab ${isActive ? "is-on" : ""}`}
        >
          <span className="flat-tab-ic"><item.icon size={22} weight="bold" /></span>
          {item.label}
        </NavLink>
      ))}
    </nav>
  );
}

export function TopStats({
  title,
  subtitle,
  xp,
  streak,
  onBack,
  studied,
  goal,
}: {
  title: string;
  subtitle: string;
  xp: number;
  streak: number;
  onBack?: () => void;
  studied?: number;
  goal?: number;
}) {
  return (
    <header className="relative z-20 px-3 pt-[max(10px,env(safe-area-inset-top))]">
      <div className="flex items-center justify-between gap-2">
        {onBack ? (
          <button type="button" onClick={onBack} className="flat-pill is-icon" aria-label="Назад">
            <ArrowLeft size={20} weight="bold" />
          </button>
        ) : (
          <div className="flat-wordmark">Yappo</div>
        )}
        <div className="flex shrink-0 items-center gap-1.5">
          {typeof goal === "number" && <GoalRing value={studied || 0} goal={goal} />}
          <span className="flat-pill is-sun"><Star size={15} weight="fill" />{xp}</span>
          <span className="flat-pill is-coral"><Fire size={15} weight="fill" />{streak}</span>
          <MuteButton />
        </div>
      </div>
      <div className="mt-3 min-w-0 px-2 text-center">
        <div className="line-clamp-2 font-display text-[22px] font-extrabold leading-tight text-cream">{title}</div>
        <div className="mt-1.5 truncate text-[11px] font-bold uppercase tracking-[0.12em] text-cream/60">{subtitle}</div>
      </div>
    </header>
  );
}
