import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError, api, haptic } from "../api";
import { Parrot } from "../components/Parrot";
import { ArrowClockwise, ArrowLeft, Cards, Check, Coins, Lightning, Timer, Trophy } from "../components/icons";
import { prefersReducedMotion } from "../lib/motion";
import { useApp } from "../state";
import type { User } from "../types";

type GameId = "phrase_rush" | "parrot_mistake" | "pairs";

interface GameCard {
  id: GameId;
  name: string;
  reward: number;
  best: number;
  plays_today: number;
}
interface RushItem { id: string; prompt: string; tokens: string[] }
interface MistakeItem { id: string; prompt: string; words: string[]; options: string[] }
interface PairCard { id: string; kind: "word" | "translation"; text: string }
interface Round<T> { round_id: string; items: T[]; time_limit_s: number }
interface Result { score: number; correct: number; total: number; coins_earned: number; streak: number; best: number; new_best: boolean; user?: User }

const META: Record<GameId, { blurb: string; tone: string; icon: typeof Lightning }> = {
  phrase_rush: { blurb: "Собирай фразы из слов, пока идёт таймер.", tone: "is-sun", icon: Lightning },
  parrot_mistake: { blurb: "Яппо вставил не то слово. Найди и поправь.", tone: "is-coral", icon: ArrowClockwise },
  pairs: { blurb: "Соедини слова с переводом.", tone: "is-lime", icon: Cards },
};
const PAIR_COLORS = ["#FFC22E", "#4FA3FF", "#FF6159", "#79D13C", "#9B6CF0", "#FF9BC2"];

export function GamesScreen() {
  const navigate = useNavigate();
  const { user, notify } = useApp();
  const [games, setGames] = useState<GameCard[] | null>(null);
  const [playing, setPlaying] = useState<GameCard | null>(null);

  function load() {
    api<GameCard[]>("/api/games")
      .then((data) => setGames(Array.isArray(data) ? data : []))
      .catch((error: Error) => notify(error.message));
  }
  useEffect(load, [notify]);

  if (playing) {
    return (
      <GameRun
        game={playing}
        onExit={() => {
          setPlaying(null);
          load();
        }}
      />
    );
  }

  return (
    <div className="gm-screen">
      <header className="wr-head">
        <button type="button" className="flat-pill is-icon" onClick={() => navigate("/")} aria-label="На карту">
          <ArrowLeft size={20} weight="bold" />
        </button>
        <h1>Игры</h1>
        <span className="flat-pill is-sun" aria-label="Монеты"><Coins size={16} weight="fill" />{user?.coins ?? 0}</span>
      </header>
      <section className="gm-hero">
        <Parrot pose="point" className="gm-hero-parrot" still={prefersReducedMotion()} />
        <p className="world-bubble">Повторим слова из пройденных уроков? За раунд от 50% — монеты.</p>
      </section>
      <div className="gm-list">
        {!games && Array.from({ length: 3 }, (_, index) => <div key={index} className="gm-card is-ghost" />)}
        {games?.map((game) => {
          const meta = META[game.id] || META.pairs;
          const Icon = meta.icon;
          return (
            <button key={game.id} type="button" className={`gm-card ${meta.tone}`} onClick={() => { haptic("light"); setPlaying(game); }}>
              <span className="gm-card-ic"><Icon size={26} weight="fill" /></span>
              <span className="gm-card-copy">
                <b>{game.name}</b>
                <span>{meta.blurb}</span>
                <span className="gm-card-meta">
                  <i><Coins size={13} weight="fill" />+{game.reward}</i>
                  <i><Trophy size={13} weight="fill" />{game.best}%</i>
                  {game.plays_today > 0 && <i>сегодня {game.plays_today}</i>}
                </span>
              </span>
            </button>
          );
        })}
        {games && games.length === 0 && <p className="text-center font-bold text-cream/70">Игры откроются после первого урока.</p>}
      </div>
    </div>
  );
}

function GameRun({ game, onExit }: { game: GameCard; onExit: () => void }) {
  const { setUser, notify } = useApp();
  const [round, setRound] = useState<Round<RushItem | MistakeItem | PairCard> | null>(null);
  const [left, setLeft] = useState(0);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState("");
  const started = useRef(0);
  const answers = useRef<Record<string, unknown>>({});
  const sent = useRef(false);

  async function start() {
    setRound(null);
    setResult(null);
    setError("");
    sent.current = false;
    answers.current = {};
    try {
      const next = await api<Round<RushItem | MistakeItem | PairCard>>(`/api/games/${game.id}/start`, { method: "POST", body: "{}" });
      setRound(next);
      setLeft(next.time_limit_s);
      started.current = Date.now();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Не получилось начать");
    }
  }
  useEffect(() => {
    void start();
  }, [game.id]);

  useEffect(() => {
    if (!round || result) return;
    const timer = window.setInterval(() => {
      const rest = round.time_limit_s - Math.floor((Date.now() - started.current) / 1000);
      setLeft(Math.max(0, rest));
      if (rest <= 0) void finish();
    }, 500);
    return () => window.clearInterval(timer);
  }, [round, result]);

  async function finish() {
    if (!round || sent.current) return;
    sent.current = true;
    try {
      const res = await api<Result>(`/api/games/${game.id}/finish`, {
        method: "POST",
        body: JSON.stringify({ round_id: round.round_id, answers: answers.current, elapsed_ms: Date.now() - started.current }),
      });
      if (res.user) setUser(res.user);
      haptic(res.score >= 50 ? "success" : "light");
      setResult(res);
    } catch (reason) {
      const message = reason instanceof ApiError || reason instanceof Error ? reason.message : "Раунд не засчитан";
      notify(message);
      setError(message);
    }
  }

  const answer = (id: string, value: unknown) => {
    answers.current[id] = value;
  };

  return (
    <div className="gm-screen">
      <header className="wr-head">
        <button type="button" className="flat-pill is-icon" onClick={onExit} aria-label="К играм">
          <ArrowLeft size={20} weight="bold" />
        </button>
        <h1 className="gm-title">{game.name}</h1>
        <span className={`flat-pill ${left <= 10 && round && !result ? "is-coral" : "is-sun"}`} aria-label="Осталось секунд">
          <Timer size={16} weight="bold" />{round ? `${left} с` : "…"}
        </span>
      </header>
      {round && !result && (
        <div className="lesson-progress gm-time" aria-hidden>
          <div className="lesson-progress-fill" style={{ width: `${(left / round.time_limit_s) * 100}%` }} />
        </div>
      )}
      {error && !result && (
        <div className="flat-card gm-panel text-center">
          <p className="font-bold">{error}</p>
          <button type="button" className="flat-btn mt-3 w-full" onClick={() => void start()}>Ещё раз</button>
        </div>
      )}
      {result ? (
        <ResultCard result={result} onAgain={() => void start()} onExit={onExit} />
      ) : round && !error ? (
        game.id === "phrase_rush" ? (
          <PhraseRush items={round.items as RushItem[]} onAnswer={answer} onDone={() => void finish()} />
        ) : game.id === "parrot_mistake" ? (
          <Mistake items={round.items as MistakeItem[]} onAnswer={answer} onDone={() => void finish()} />
        ) : (
          <Pairs cards={round.items as PairCard[]} onAnswer={answer} onDone={() => void finish()} />
        )
      ) : (
        !error && <div className="gm-panel flat-card is-ghost" />
      )}
    </div>
  );
}

function Step({ index, total }: { index: number; total: number }) {
  return <p className="flat-kicker gm-step">Задание {Math.min(index + 1, total)} из {total}</p>;
}

function PhraseRush({ items, onAnswer, onDone }: { items: RushItem[]; onAnswer: (id: string, value: unknown) => void; onDone: () => void }) {
  const [index, setIndex] = useState(0);
  const [built, setBuilt] = useState<number[]>([]);
  const item = items[index];
  if (!item) return null;
  const next = () => {
    onAnswer(item.id, built.map((tokenIndex) => item.tokens[tokenIndex]));
    setBuilt([]);
    haptic("light");
    if (index + 1 >= items.length) onDone();
    else setIndex(index + 1);
  };
  return (
    <div className="flat-card gm-panel">
      <Step index={index} total={items.length} />
      <p className="gm-rule">Переведи на изучаемый язык: нажимай слова по порядку, чтобы собрать фразу.</p>
      <h2 className="gm-prompt">{item.prompt}</h2>
      <div className="build-slot mt-3 flex flex-wrap gap-2">
        {built.map((tokenIndex) => (
          <button key={tokenIndex} type="button" className="tile-token tile-token-lit" onClick={() => setBuilt(built.filter((value) => value !== tokenIndex))}>
            {item.tokens[tokenIndex]}
          </button>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {item.tokens.map((token, tokenIndex) =>
          built.includes(tokenIndex) ? (
            <span key={tokenIndex} className="tile-token gm-token-gone">{token}</span>
          ) : (
            <button key={tokenIndex} type="button" className="tile-token" onClick={() => setBuilt([...built, tokenIndex])}>
              {token}
            </button>
          ),
        )}
      </div>
      <button type="button" className="flat-btn mt-4 w-full" disabled={built.length === 0} onClick={next}>
        <Check size={18} weight="bold" />
        {index + 1 >= items.length ? "Готово" : "Дальше"}
      </button>
    </div>
  );
}

function Mistake({ items, onAnswer, onDone }: { items: MistakeItem[]; onAnswer: (id: string, value: unknown) => void; onDone: () => void }) {
  const [index, setIndex] = useState(0);
  const [wrong, setWrong] = useState<number | null>(null);
  const [fix, setFix] = useState("");
  const item = items[index];
  if (!item) return null;
  const next = () => {
    onAnswer(item.id, { index: wrong, word: fix });
    setWrong(null);
    setFix("");
    haptic("light");
    if (index + 1 >= items.length) onDone();
    else setIndex(index + 1);
  };
  return (
    <div className="flat-card gm-panel">
      <Step index={index} total={items.length} />
      <div className="gm-parrot-says">
        <Parrot pose="idle" className="gm-mini-parrot" still />
        <div className="gm-says">
          {item.words.map((word, wordIndex) => (
            <button
              key={`${word}-${wordIndex}`}
              type="button"
              className={`gm-word ${wrong === wordIndex ? "is-wrong" : ""}`}
              onClick={() => { setWrong(wordIndex); setFix(""); }}
            >
              {wrong === wordIndex && fix ? fix : word}
            </button>
          ))}
        </div>
      </div>
      <p className="gm-hint">{item.prompt}</p>
      <p className="gm-rule">В фразе одно слово лишнее. Нажми его и выбери замену.</p>
      <p className="flat-kicker mt-3">{wrong === null ? "Тапни слово, которое не на месте" : "Чем заменить?"}</p>
      <div className="mt-2 grid grid-cols-3 gap-2">
        {item.options.map((option) => (
          <button key={option} type="button" className={`choice-btn px-2 py-3 text-sm ${fix === option ? "choice-on" : ""}`} disabled={wrong === null} onClick={() => setFix(option)}>
            {option}
          </button>
        ))}
      </div>
      <button type="button" className="flat-btn mt-4 w-full" disabled={wrong === null || !fix} onClick={next}>
        <Check size={18} weight="bold" />
        {index + 1 >= items.length ? "Готово" : "Дальше"}
      </button>
    </div>
  );
}

function Pairs({ cards, onAnswer, onDone }: { cards: PairCard[]; onAnswer: (id: string, value: unknown) => void; onDone: () => void }) {
  const words = useMemo(() => cards.filter((card) => card.kind === "word"), [cards]);
  const translations = useMemo(() => cards.filter((card) => card.kind === "translation"), [cards]);
  const [links, setLinks] = useState<Record<string, string>>({});
  const [pick, setPick] = useState("");
  const color = (wordId: string) => PAIR_COLORS[words.findIndex((word) => word.id === wordId) % PAIR_COLORS.length];
  const linkedBy = (translationId: string) => Object.keys(links).find((wordId) => links[wordId] === translationId);
  const done = words.length > 0 && Object.keys(links).length === words.length;
  const chooseTranslation = (translationId: string) => {
    if (!pick) return;
    const next = { ...links };
    const previous = linkedBy(translationId);
    if (previous) delete next[previous];
    next[pick] = translationId;
    setLinks(next);
    setPick("");
    haptic("light");
  };
  return (
    <div className="flat-card gm-panel">
      <p className="flat-kicker gm-step">Пары: {Object.keys(links).length} из {words.length}</p>
      <p className="gm-rule">Нажми слово слева, затем его перевод справа. Верно или нет, узнаешь в конце раунда.</p>
      <div className="gm-pairs">
        <div className="grid gap-2">
          {words.map((word) => (
            <button
              key={word.id}
              type="button"
              className={`choice-btn gm-pair ${pick === word.id ? "choice-on" : ""}`}
              style={links[word.id] ? { background: color(word.id) } : undefined}
              onClick={() => setPick(pick === word.id ? "" : word.id)}
            >
              {word.text}
            </button>
          ))}
        </div>
        <div className="grid gap-2">
          {translations.map((card) => {
            const owner = linkedBy(card.id);
            return (
              <button
                key={card.id}
                type="button"
                className="choice-btn gm-pair"
                style={owner ? { background: color(owner) } : undefined}
                disabled={!pick}
                onClick={() => chooseTranslation(card.id)}
              >
                {card.text}
              </button>
            );
          })}
        </div>
      </div>
      <button
        type="button"
        className="flat-btn mt-4 w-full"
        disabled={!done}
        onClick={() => {
          Object.entries(links).forEach(([wordId, translationId]) => onAnswer(wordId, translationId));
          onDone();
        }}
      >
        <Check size={18} weight="bold" /> Проверить
      </button>
    </div>
  );
}

function ResultCard({ result, onAgain, onExit }: { result: Result; onAgain: () => void; onExit: () => void }) {
  const good = result.score >= 50;
  return (
    <div className="gm-result">
      <Parrot pose={good ? "celebrate" : "idle"} className="gm-result-parrot" still={prefersReducedMotion()} />
      <p className="complete-bubble">{good ? (result.new_best ? "Новый рекорд! Так держать." : "Отлично, слова на месте.") : "Почти! Ещё раунд — и запомнится."}</p>
      <div className="flat-card complete-card">
        <div className="flat-kicker">Раунд окончен</div>
        <div className="complete-xp">{result.score}%</div>
        <div className="complete-tiles">
          <div className="complete-tile">
            <strong><Check size={18} weight="bold" /> {result.correct}/{result.total}</strong>
            <span>верно</span>
          </div>
          <div className="complete-tile complete-tile-goal">
            <Coins size={26} weight="fill" className="text-sun-d" />
            <div>
              <strong>+{result.coins_earned}</strong>
              <span>{result.coins_earned ? "монет" : "без монет"} · рекорд {result.best}%</span>
            </div>
          </div>
        </div>
        <button type="button" className="flat-btn w-full" onClick={onAgain}>
          <ArrowClockwise size={18} weight="bold" /> Ещё раунд
        </button>
        <button type="button" className="street-back mt-1" onClick={onExit}>К играм</button>
      </div>
    </div>
  );
}
