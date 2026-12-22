import { useLayoutEffect, useRef } from "react";
import type { PracticeKind } from "../lib/writing";

const keys: Record<string,string> = {
  de:"äöüß", fr:"éèêëàâîïôùûüçœ", es:"áéíóúüñ¿¡", it:"àèéìòù",
};

export function WrittenAnswer({ value, update, check, lang, gap, kind, checked }: {
  value: string; update: (next: string) => void; check: () => void;
  lang: string; gap: string[] | null; kind: PracticeKind; checked: boolean;
}) {
  const ref = useRef<HTMLInputElement>(null);
  const retry = useRef(false);
  const label = gap ? "Пропущенное слово" : kind === "dictation" ? "Запись на слух" : "Ваш перевод";
  const letters = keys[lang.split(/[-_]/)[0]] || "";

  useLayoutEffect(() => {
    const field = ref.current;
    const screen = field?.closest<HTMLElement>(".learning");
    if (!field || !screen) return;
    if (checked) { retry.current = true; return; }
    // iOS WebViews can keep the layout viewport at its original height while
    // the keyboard covers half of it. Follow the actual visible viewport.
    const viewport = window.visualViewport;
    const resize = () => {
      if (viewport && viewport.scale === 1) {
        screen.style.setProperty("--typing-height", Math.round(viewport.height) + "px");
        screen.classList.toggle("short-input", viewport.height < 545);
      }
    };
    screen.classList.add("practice-input");
    resize();
    viewport?.addEventListener("resize", resize);
    if (retry.current) {
      field.focus({preventScroll:true});
      field.setSelectionRange(value.length, value.length);
    }
    return () => {
      viewport?.removeEventListener("resize", resize);
      screen.style.removeProperty("--typing-height");
      screen.classList.remove("practice-input","short-input");
    };
  }, [checked]);

  function insert(letter: string) {
    const field = ref.current;
    if (!field || checked) return;
    const start = field.selectionStart ?? value.length;
    const end = field.selectionEnd ?? start;
    if (value.length - (end-start) + letter.length > 200) return;
    field.focus({preventScroll:true});
    field.setRangeText(letter,start,end,"end");
    update(field.value);
  }

  return <div className="write-block">
    <label className={gap ? "write-answer fill-word" : "write-answer"}>
      {gap?.[0]}<input ref={ref} aria-label={label} lang={lang}
        value={value} autoFocus={kind !== "dictation"} autoComplete="off" autoCorrect="off"
        autoCapitalize="off" spellCheck={false} enterKeyHint="done" disabled={checked}
        placeholder={gap ? "" : kind === "dictation" ? "Напишите, что услышали" : "Введите перевод"}
        maxLength={200} onChange={event => update(event.target.value)}
        onKeyDown={event => {
          if (event.key === "Enter" && !event.nativeEvent.isComposing && event.keyCode !== 229) {
            event.preventDefault();
            check();
          }
        }}/>{gap?.[1]}
    </label>
    {!checked && letters && <div className="letter-keys" role="group" aria-label="Символы языка">
      {Array.from(letters).map(letter => <button key={letter} type="button" lang={lang}
        aria-label={letter}
        onMouseDown={event => event.preventDefault()} onClick={() => insert(letter)}>{letter}</button>)}
    </div>}
  </div>;
}

export function SampleAnswer({ target, focus, lang }: { target:string; focus?:string; lang:string }) {
  const text = target.toLowerCase().replace(/[‘’]/gu, "'");
  const start = focus ? text.indexOf(focus) : -1;
  return <strong className="writing-sample" lang={lang}>
    {focus && start >= 0 ? <>{target.slice(0,start)}<mark>{target.slice(start,start+focus.length)}</mark>{target.slice(start+focus.length)}</> : target}
  </strong>;
}
