import { ArrowLeft, Play, Star } from "./icons";
import { useEffect, useMemo } from "react";
import { createPortal } from "react-dom";
import { streetSvg } from "../art/street";
import { storyFor } from "../art/cities";
import type { CityArt } from "../art/citykit";
import type { Place } from "../art/london";
import type { PathNode } from "../types";

const TINTS = ["#FFE29A", "#CFE8FF", "#E8FBCF", "#FFD1CC"];

/** Full-screen street scene in front of a London stop. Only the Baker Street café is drawn; other stops reuse it as a template. */
export function StreetScene({
  art,
  total,
  place,
  node,
  xp,
  night,
  onBack,
  onStart,
}: {
  art: CityArt;
  total: number;
  place: Place;
  node: PathNode;
  xp: number;
  night: boolean;
  onBack: () => void;
  onStart: () => void;
}) {
  const story = storyFor(art, place);
  const svg = useMemo(() => streetSvg(story, night, art.street), [story, night, art]);
  useEffect(() => {
    const back = window.Telegram?.WebApp?.BackButton;
    if (!back) return;
    back.show();
    back.onClick(onBack);
    return () => {
      back.offClick(onBack);
      back.hide();
    };
  }, [onBack]);
  const locked = node.status === "locked";
  return createPortal(
    <div className="street" role="dialog" aria-modal="true" aria-label={`${place.en}: ${node.title}`}>
      <div className="street-art" dangerouslySetInnerHTML={{ __html: svg }} />
      <div className="street-bar">
        <button type="button" className="flat-pill is-icon" onClick={onBack} aria-label="Назад на карту">
          <ArrowLeft size={20} weight="bold" />
        </button>
        <span className="flat-pill is-ink street-title">{place.en}</span>
        <span className="flat-pill is-sun"><Star size={15} weight="fill" />{xp}</span>
      </div>
      <section className="street-sheet">
        <div className="street-head">
          <div>
            <p className="flat-kicker">Урок {place.n} из {total} · {art.voice.name}</p>
            <h2>{node.title}</h2>
          </div>
          <span className="street-xp">+{node.xp}<Star size={18} weight="fill" color="#D18E00" /></span>
        </div>
        <p className="street-about">{story.about}</p>
        <div className="street-words">
          {story.words.map((word, index) => (
            <span key={word} style={{ background: TINTS[index % TINTS.length] }}>{word}</span>
          ))}
        </div>
        <button type="button" className="flat-btn street-cta" onClick={onStart} disabled={locked}>
          <Play size={18} weight="fill" />
          {node.status === "done" ? "Пройти ещё раз" : "Начать урок"}
        </button>
        <button type="button" className="street-back" onClick={onBack}>Назад на карту</button>
      </section>
    </div>,
    document.body,
  );
}
