import { useSyncExternalStore } from "react";
import { configureMusic, musicEnabled, musicLevel } from "../lib/music";
import { isMuted, setMuted } from "../lib/sound";

function subscribe(sync: () => void) {
  window.addEventListener("yappo-sound", sync);
  return () => window.removeEventListener("yappo-sound", sync);
}

export function MusicButton() {
  const muted = useSyncExternalStore(subscribe, isMuted);
  const enabled = useSyncExternalStore(subscribe, musicEnabled);
  const playing = enabled && !muted;
  const label = muted ? "Включить звук и музыку" : playing ? "Выключить музыку" : "Включить музыку";
  return (
    <button className="journey-round map-music" type="button" aria-label={label} title={label}
      onClick={() => {
        if (muted) setMuted(false);
        configureMusic(!playing);
      }}>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeLinecap="round" strokeWidth="2" width="21" height="21" aria-hidden>
        <path d="M8 17V6L20 3V14M8 9L20 6"/>
        <g fill="currentColor"><ellipse cx="5.5" cy="18" rx="2.5" ry="2"/><ellipse cx="17.5" cy="15" rx="2.5" ry="2"/></g>
        {!playing && <path d="M3 3L21 21" />}
      </svg>
    </button>
  );
}

export function MusicSettings() {
  const enabled = useSyncExternalStore(subscribe, musicEnabled);
  const volume = useSyncExternalStore(subscribe, musicLevel);
  const muted = useSyncExternalStore(subscribe, isMuted);
  return (
    <fieldset className="glass mt-4 px-4 py-3">
      <legend className="sr-only">Звук на этом устройстве</legend>
      <label className="flex items-center justify-between gap-3 text-sm font-bold">
        Фоновая музыка
        <input type="checkbox" className="h-5 w-5 accent-emerald-400" checked={enabled && !muted}
          disabled={muted} onChange={event => configureMusic(event.target.checked)} />
      </label>
      {muted ? <button type="button" className="mt-2 text-sm underline" onClick={() => setMuted(false)}>Включить звук приложения</button>
        : enabled && <label className="mt-2 flex items-center gap-3 text-sm">
          <span className="sr-only">Громкость музыки</span>
          <input type="range" min={1} max={100} value={volume} className="h-8 min-w-0 flex-1 accent-emerald-400"
            onChange={event => configureMusic(true, Number(event.target.value))} />
          <span className="w-12 text-right tabular-nums" aria-hidden>{volume}%</span>
        </label>}
      <p className="mt-1 text-xs text-cream/75">На уроках музыка тише, чем на карте. Во время озвучки, записи и звонков она на паузе.</p>
    </fieldset>
  );
}
