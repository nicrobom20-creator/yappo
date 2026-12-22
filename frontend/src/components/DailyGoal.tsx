import { useState } from "react";
import { haptic } from "../api";

const options = [
  { value: 5, title: "Лёгкий темп", sub: "Один короткий урок" },
  { value: 10, title: "Оптимально", sub: "Урок и повторение слов" },
  { value: 15, title: "Интенсив", sub: "Урок, слова и разговор" },
];

function clamp(n: number) {
  return Math.max(5, Math.min(45, Math.round(n)));
}

export function DailyGoal({ value, onChange }: { value: number; onChange: (minutes: number) => void }) {
  const [custom, setCustom] = useState(!options.some(o => o.value === value));
  const [amount, setAmount] = useState(String(custom ? value : 20));
  const update = (n: number) => {
    const next = clamp(n);
    setCustom(true);
    setAmount(String(next));
    onChange(next);
  };
  return <div className="onb-time-list" role="group" aria-label="Минут в день">
    {options.map(opt => {
      const active = !custom && value === opt.value;
      return <button key={opt.value} type="button" aria-pressed={active}
        className={`choice-btn onb-time-opt ${active ? "choice-on" : ""}`}
        onClick={() => { haptic("select"); setCustom(false); onChange(opt.value); }}>
        <span className="onb-time-num">{opt.value}</span>
        <span className="onb-time-body">
          <span className="onb-time-title">{opt.title}</span>
          <span className="onb-time-sub">{opt.sub}</span>
        </span>
        <span className={`onb-radio ${active ? "is-on" : ""}`} aria-hidden />
      </button>;
    })}
    <div className={`choice-btn onb-time-opt onb-time-custom ${custom ? "choice-on" : ""}`}>
      <button type="button" className="onb-time-body text-left" aria-pressed={custom}
        onClick={() => { haptic("select"); update(Number(amount)); }}>
        <span className="onb-time-title">Своё время</span>
        <span className="onb-time-sub">5–45 минут</span>
      </button>
      <span className="onb-stepper">
        <button type="button" aria-label="Уменьшить на 5 минут" onClick={() => update(Number(amount)-5)}>−</button>
        <input type="text" inputMode="numeric" pattern="[0-9]*" maxLength={2}
          aria-label="Своё время в минутах" value={amount}
          onFocus={e => { setCustom(true); onChange(clamp(Number(amount))); e.currentTarget.select(); }}
          onChange={e => {
            const raw = e.target.value;
            if (/^\d{0,2}$/.test(raw)) {
              setAmount(raw);
              setCustom(true);
              onChange(clamp(Number(raw)));
            }
          }}
          onBlur={() => update(Number(amount))} />
        <span className="onb-stepper-unit">мин</span>
        <button type="button" aria-label="Увеличить на 5 минут" onClick={() => update(Number(amount)+5)}>+</button>
      </span>
    </div>
  </div>;
}
