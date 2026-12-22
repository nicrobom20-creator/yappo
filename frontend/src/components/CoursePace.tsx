import { useRef, useState } from "react";
import { api } from "../api";
import type { CoursePace } from "../types";
import { stopSpeech } from "../lib/speech";
import { Check, X } from "./icons";

const choices = [
  ["beginner", "Короткие фразы", "A coffee, please."],
  ["mid", "Обычные диалоги", "Could I have the bill?"],
  ["advanced", "Свободная речь", "That really hit the spot."],
] as const;

export function nextPace(pace?: CoursePace) {
  if (pace?.reason === "easier") return "Начнём следующий урок с более простых фраз. Прогресс сохранён.";
  if (pace?.reason === "harder") return "Несколько проверок без ошибок. В следующем уроке попробуем фразы посложнее.";
  return "";
}

function Bars({ count }: { count: number }) {
  return <svg className="pace-bars" viewBox="0 0 24 24" width="23" height="23" aria-hidden="true">
    {[0, 1, 2].map(i => <rect key={i} x={2+i*7} y={14-i*5} width="5" height={7+i*5} rx="2"
      fill="currentColor" opacity={i<count ? 1 : .28}/>)}
  </svg>;
}

export type PaceProps = { pace?: CoursePace | null; onChange?: (pace: CoursePace) => void; profile?: boolean };
export function PacePicker({ pace, onChange, profile }: PaceProps) {
  const panel = useRef<HTMLDialogElement>(null);
  const [picked, setPicked] = useState(pace?.band);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (!pace || !onChange) return null;
  const index = choices.findIndex(([band]) => pace.band === band);

  function close() {
    const modal = panel.current;
    if (modal?.close) modal.close();
    else modal?.removeAttribute("open");
  }

  async function apply() {
    if (busy || !picked || !pace || picked === pace.band) return;
    setError("");
    setBusy(true);
    try {
      const next = await api<CoursePace>("/api/course/pace", { method:"PATCH", body:JSON.stringify({band:picked}) });
      close();
      onChange?.(next);
    } catch {
      setError("Не удалось сохранить сложность. Проверьте соединение и попробуйте ещё раз.");
    } finally { setBusy(false); }
  }

  return <>
    <button className={profile ? "profile-pace" : "journey-round pace-trigger"} type="button" aria-label={profile ? undefined : "Сложность урока"} aria-haspopup="dialog"
      onClick={() => {
        stopSpeech();
        setError("");
        setPicked(pace.band);
        if (panel.current?.showModal) panel.current.showModal();
        else panel.current?.setAttribute("open", "");
      }}>
      <Bars count={index+1}/>
      {profile && <><span>Сложность английского<b>{choices[index]?.[1]}</b></span><em>Изменить</em></>}
    </button>
    <dialog className="pace-sheet" ref={panel} aria-labelledby="pace-title"
      onCancel={event => { if (busy) event.preventDefault(); }}>
      <div className="pace-title">
        <h2 id="pace-title">Сложность английского</h2>
        <button type="button" disabled={busy} onClick={close} aria-label="Закрыть выбор сложности"><X size={20}/></button>
      </div>
      <p>Выберите понятный пример. Яппо подстроит следующие задания по вашим ответам.</p>
      <div className="pace-list">
        {choices.map(([band, title, example], i) => <button key={band} type="button" aria-pressed={picked === band}
          disabled={busy} onClick={() => setPicked(band)}>
          <Bars count={i+1}/>
          <span><b>{title}</b><span lang="en">{example}</span></span>
          {picked === band && <Check size={21}/>}
        </button>)}
      </div>
      {error && <p role="alert">{error}</p>}
      <p className="pace-hint">{!profile && "При смене сложности занятие начнётся заново. "}Пройденные уроки и опыт сохранятся.</p>
      <button type="button" className="nw-go" disabled={busy} onClick={picked === pace.band ? close : apply}>
        {busy ? "Сохраняю…" : picked === pace.band ? "Продолжить" : profile ? "Сохранить" : "Начать с этой сложностью"}
      </button>
    </dialog>
  </>;
}
