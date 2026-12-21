import { memo, useEffect, useLayoutEffect, useMemo, useRef, type KeyboardEvent } from "react";
import { smooth, type Place } from "../art/london";
import type { CityArt } from "../art/citykit";
import { parrotInner } from "../art/parrot";
import { prefersReducedMotion } from "../lib/motion";
import type { PathNode } from "../types";

const INK = "#161B3D";
export interface MapStop {
  place: Place;
  node: PathNode;
}

/** Splits a short line into at most three lines for the SVG bubble. */
function wrap(text: string, max = 20) {
  const words = text.split(" ");
  const lines: string[] = [];
  let line = "";
  for (const word of words) {
    if ((line + " " + word).trim().length > max && line) {
      lines.push(line);
      line = word;
    } else line = (line + " " + word).trim();
  }
  if (line) lines.push(line);
  return lines.slice(0, 3);
}

const Layer = memo(function Layer({ html, className, view }: { html: string; className: string; view: string }) {
  return <svg className={className} viewBox={view} preserveAspectRatio="xMinYMin meet" aria-hidden dangerouslySetInnerHTML={{ __html: html }} />;
});

/** Short name for the on-map label ("Кафе · Бейкер-стрит" -> "Бейкер-стрит"). */
const shortName = (name: string) => name.replace(/^Кафе · /, "");

/** Distance from a point to the trail (a polyline through the stop centres). */
function trailDistance(px: number, py: number, pts: number[][]) {
  let m = 1e9;
  for (let i = 0; i < pts.length; i++) {
    const [ax, ay] = pts[i];
    const [bx, by] = pts[i + 1] || pts[i];
    const vx = bx - ax, vy = by - ay;
    const t = Math.max(0, Math.min(1, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy || 1)));
    m = Math.min(m, Math.hypot(px - (ax + t * vx), py - (ay + t * vy)));
  }
  return m;
}

/** Picks the candidate whose sample points stay farthest from the trail (and inside the view). */
function bestSpot<T extends { samples: number[][]; top?: number; clash?: boolean }>(candidates: T[], pts: number[][], bounds: { x: number; w: number }, minTop = -1e9) {
  const min = bounds.x + 6;
  const max = bounds.x + bounds.w - 6;
  let best = candidates[0];
  let bestScore = -1e9;
  for (const c of candidates) {
    let score = Math.min(...c.samples.map(([x, y]) => trailDistance(x, y, pts)));
    for (const [x] of c.samples) if (x < min || x > max) score -= 200;
    if (c.clash) score -= 500; // overlaps the lesson label
    if (c.top !== undefined && c.top < minTop) score -= 200; // would slide under the header chips
    if (score > bestScore) { best = c; bestScore = score; }
  }
  return best;
}

function NodeMark({ stop, onOpen, labelAt }: { stop: MapStop; onOpen: (stop: MapStop) => void; labelAt?: [number, number] }) {
  const { place, node } = stop;
  const { x, y } = place;
  const st = node.status;
  const name = shortName(place.name);
  const w = name.length * 6.6 + 22;
  const [lx, ly] = labelAt || [0, 44];
  const num = (fill: string, size = 12) => (
    <text x={x} y={y + size * 0.36} textAnchor="middle" fontFamily="Unbounded" fontWeight={800} fontSize={size} fill={fill}>{place.n}</text>
  );
  const status = st === "done" ? "пройдено" : st === "current" ? "сейчас" : "закрыто";
  const onKey = (event: KeyboardEvent) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      onOpen(stop);
    }
  };
  return (
    <g
      className={`lmap-node is-${st}`}
      role="button"
      tabIndex={0}
      aria-label={`${place.n}. ${place.name}: ${node.title}, ${status}`}
      onClick={() => onOpen(stop)}
      onKeyDown={onKey}
    >
      <circle cx={x} cy={y} r={30} fill="transparent" />
      {st === "done" && (
        <>
          <circle cx={x} cy={y + 3} r={17} fill="#3F8F14" stroke={INK} strokeWidth={3} />
          <circle cx={x} cy={y} r={17} fill="#79D13C" stroke={INK} strokeWidth={3} />
          <path d={`M${x - 7} ${y + 0.5} l5.2 5.2 l9 -10.4`} fill="none" stroke="#fff" strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" />
        </>
      )}
      {st === "current" && (
        <>
          <circle className="lmap-ring" cx={x} cy={y} r={36} fill="none" stroke="#FFC22E" strokeWidth={3.6} strokeDasharray="3 8" strokeLinecap="round" />
          <circle cx={x} cy={y + 5} r={27} fill="#D18E00" stroke={INK} strokeWidth={3.6} />
          <circle cx={x} cy={y} r={27} fill="#FFC22E" stroke={INK} strokeWidth={3.6} />
          <path d={`M${x - 7} ${y - 11} L${x + 13} ${y} L${x - 7} ${y + 11}Z`} fill={INK} stroke={INK} strokeWidth={3} strokeLinejoin="round" />
          <g transform={`translate(${x + lx} ${y + ly})`}>
            <rect x={-w / 2} y={-12} width={w} height={24} rx={12} fill={INK} transform="translate(0 3)" />
            <rect x={-w / 2} y={-12} width={w} height={24} rx={12} fill="#fff" stroke={INK} strokeWidth={3} />
            <text y={4.6} textAnchor="middle" fontFamily="Onest" fontWeight={800} fontSize={13} fill={INK}>{name}</text>
          </g>
        </>
      )}
      {st === "locked" && (
        <>
          <circle cx={x} cy={y + 3} r={17} fill="#9AA5D6" stroke={INK} strokeWidth={3} />
          <circle cx={x} cy={y} r={17} fill="#DCE2FA" stroke={INK} strokeWidth={3} />
          {num("#5B67A8", 13)}
        </>
      )}
    </g>
  );
}

export function LondonMap({
  art,
  stops,
  night,
  bubble,
  onOpen,
  onFind,
  padTop = 64,
  padBottom = 150,
}: {
  art: CityArt;
  stops: MapStop[];
  night: boolean;
  bubble: string;
  onOpen: (stop: MapStop) => void;
  onFind: (msg: string) => void;
  padTop?: number;
  padBottom?: number;
}) {
  const box = useRef<HTMLDivElement>(null);
  const world = useRef<HTMLDivElement>(null);
  const ground = useRef<HTMLDivElement>(null);
  const state = useRef({ s0: 1, z: 1, tx: 0, ty: 0, cw: 390, ch: 600, moved: 0 });
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const pinch = useRef<{ d: number; z: number; mx: number; my: number } | null>(null);
  const still = prefersReducedMotion();
  const VIEW = art.view;
  const layers = art.layers(night);
  const view = `${VIEW.x} ${VIEW.y} ${VIEW.w} ${VIEW.h}`;
  const current = stops.find((stop) => stop.node.status === "current") || null;

  const route = useMemo(() => {
    const pts = stops.map((stop) => [stop.place.x, stop.place.y]);
    const lastOpen = Math.max(0, ...stops.map((stop, index) => (stop.node.status === "locked" ? 0 : index)));
    return {
      done: pts.length > 1 && lastOpen > 0 ? smooth(pts.slice(0, lastOpen + 1)) : "",
      rest: pts.length > 1 ? smooth(pts.slice(lastOpen)) : "",
    };
  }, [stops]);

  function apply() {
    const st = state.current;
    const W = VIEW.w * st.s0 * st.z;
    const H = VIEW.h * st.s0 * st.z;
    const minX = Math.min(0, st.cw - W);
    const minY = Math.min(padTop, st.ch - H - padBottom);
    st.tx = Math.max(minX, Math.min(0, st.tx));
    st.ty = Math.max(minY, Math.min(padTop, st.ty));
    if (world.current) world.current.style.transform = `translate3d(${st.tx}px, ${st.ty}px, 0) scale(${st.z})`;
    if (ground.current && !still) {
      const cx = (minX + 0) / 2, cy = (minY + padTop) / 2;
      ground.current.style.transform = `translate3d(${((st.tx - cx) * 0.035).toFixed(2)}px, ${((st.ty - cy) * 0.035).toFixed(2)}px, 0)`;
    }
  }

  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    const fit = () => {
      const st = state.current;
      st.cw = el.clientWidth;
      st.ch = el.clientHeight;
      st.s0 = st.cw / 390;
      if (world.current) {
        world.current.style.width = `${VIEW.w * st.s0}px`;
        world.current.style.height = `${VIEW.h * st.s0}px`;
      }
      const focus = current?.place || stops[0]?.place || { x: 195, y: 400 };
      st.tx = (VIEW.x - 0) * st.s0;
      st.ty = st.ch * (art.key === "london" ? 0.55 : 0.5) - (focus.y - VIEW.y) * st.s0;
      apply();
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => ro.disconnect();
  }, [current?.place.id, art.key]);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const onWheel = (event: WheelEvent) => {
      event.preventDefault();
      zoomAt(event.clientX, event.clientY, state.current.z * (event.deltaY < 0 ? 1.12 : 0.9));
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);

  function zoomAt(clientX: number, clientY: number, next: number) {
    const st = state.current;
    const rect = box.current!.getBoundingClientRect();
    const z = Math.max(1, Math.min(2.2, next));
    const px = clientX - rect.left, py = clientY - rect.top;
    st.tx = px - ((px - st.tx) * z) / st.z;
    st.ty = py - ((py - st.ty) * z) / st.z;
    st.z = z;
    apply();
  }

  function onDown(event: React.PointerEvent) {
    pointers.current.set(event.pointerId, { x: event.clientX, y: event.clientY });
    if (pointers.current.size === 1) state.current.moved = 0;
    if (pointers.current.size === 2) {
      const [a, b] = [...pointers.current.values()];
      pinch.current = { d: Math.hypot(a.x - b.x, a.y - b.y), z: state.current.z, mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
    }
  }
  function onMove(event: React.PointerEvent) {
    const prev = pointers.current.get(event.pointerId);
    if (!prev) return;
    const next = { x: event.clientX, y: event.clientY };
    pointers.current.set(event.pointerId, next);
    const st = state.current;
    if (pointers.current.size >= 2 && pinch.current) {
      const [a, b] = [...pointers.current.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      st.moved += 10;
      zoomAt(pinch.current.mx, pinch.current.my, (pinch.current.z * d) / pinch.current.d);
      return;
    }
    st.tx += next.x - prev.x;
    st.ty += next.y - prev.y;
    st.moved += Math.abs(next.x - prev.x) + Math.abs(next.y - prev.y);
    apply();
  }
  function onUp(event: React.PointerEvent) {
    pointers.current.delete(event.pointerId);
    if (pointers.current.size < 2) pinch.current = null;
  }

  /** Label and parrot are placed by candidate scoring so neither sits on the trail. */
  const layout = useMemo(() => {
    if (!current) return null;
    const pts = stops.map((stop) => [stop.place.x, stop.place.y]);
    const { x, y } = current.place;
    const name = shortName(current.place.name);
    const lw = name.length * 6.6 + 22;
    const label = bestSpot(
      ([[0, 46], [0, -46], [lw / 2 + 36, 0], [-lw / 2 - 36, 0]] as [number, number][]).map(([dx, dy]) => ({
        dx, dy, samples: [[x + dx, y + dy], [x + dx - lw / 2, y + dy], [x + dx + lw / 2, y + dy]],
      })),
      pts,
      VIEW,
    );
    const size = 84;
    const lines = wrap(bubble, 16);
    const bw = Math.max(...lines.map((line) => line.length)) * 7.4 + 24;
    const bh = lines.length * 16 + 14;
    const labelRect = { x0: x + label.dx - lw / 2 - 6, x1: x + label.dx + lw / 2 + 6, y0: y + label.dy - 18, y1: y + label.dy + 18 };
    const grid = (x0: number, y0: number, x1: number, y1: number, n = 4) => {
      const out: number[][] = [];
      for (let i = 0; i <= n; i++) for (let j = 0; j <= n; j++) out.push([x0 + ((x1 - x0) * i) / n, y0 + ((y1 - y0) * j) / n]);
      return out;
    };
    const offsets = [[-84, -92], [84, -92], [-84, 84], [84, 84], [0, -112], [-100, -20], [100, -20], [-110, 50], [110, 50], [-60, 100], [60, 100], [-130, -70], [130, -70]] as [number, number][];
    const cands = offsets.map(([dx, dy]) => {
      const px = x + dx - size / 2;
      const py = y + dy - size / 2;
      const bx = Math.max(VIEW.x + 8, Math.min(px + size / 2 - bw / 2, VIEW.x + VIEW.w - 8 - bw));
      const by = py - bh - 6;
      const samples = [...grid(px + 16, py + 8, px + size - 16, py + size - 4), ...grid(bx, by, bx + bw, by + bh, 3)];
      const hit = (x0: number, y0: number, x1: number, y1: number) => x0 < labelRect.x1 && x1 > labelRect.x0 && y0 < labelRect.y1 && y1 > labelRect.y0;
      const clash = hit(bx, by, bx + bw, by + bh) || hit(px + 10, py + 10, px + size - 10, py + size);
      return { px, py, bx, by, top: by, samples, clash };
    });
    const spot = bestSpot(cands, pts, VIEW, Math.max(y - 200, VIEW.y + 96));
    return {
      label: [label.dx, label.dy] as [number, number],
      parrot: { px: spot.px, py: spot.py, size, lines, bw, bh, bx: spot.bx, by: spot.by, tail: Math.min(spot.bx + bw - 22, Math.max(spot.bx + 22, spot.px + size / 2)) },
    };
  }, [current?.place.id, bubble, stops]);
  const parrot = layout?.parrot || null;

  return (
    <div
      ref={box}
      className="lmap"
      onPointerDown={onDown}
      onPointerMove={onMove}
      onPointerUp={onUp}
      onPointerCancel={onUp}
      onClickCapture={(event) => {
        if (state.current.moved > 10) {
          event.stopPropagation();
          event.preventDefault();
        }
      }}
    >
      <div ref={world} className="lmap-world">
        <div ref={ground} className="lmap-ground">
          <Layer html={layers.ground} className="lmap-svg" view={view} />
        </div>
        <svg className="lmap-svg" viewBox={view} preserveAspectRatio="xMinYMin meet">
          <g dangerouslySetInnerHTML={{ __html: layers.buildings }} />
          {route.rest && (
            <>
              <path d={route.rest} fill="none" stroke={INK} strokeWidth={19} strokeLinecap="round" strokeLinejoin="round" />
              <path d={route.rest} fill="none" stroke="#FFE08A" strokeWidth={12} strokeLinecap="round" strokeLinejoin="round" />
              <path d={route.rest} fill="none" stroke="#fff" strokeWidth={3} strokeDasharray="1 9" strokeLinecap="round" opacity={0.9} />
            </>
          )}
          {route.done && (
            <>
              <path d={route.done} fill="none" stroke={INK} strokeWidth={19} strokeLinecap="round" strokeLinejoin="round" />
              <path d={route.done} fill="none" stroke="#79D13C" strokeWidth={12} strokeLinecap="round" strokeLinejoin="round" />
            </>
          )}
          {art.finds.map((find) => (
            <g key={find.id} className="lmap-find" role="button" tabIndex={0} aria-label={find.label} transform={`translate(${find.x} ${find.y})`} onClick={() => onFind(find.msg)} dangerouslySetInnerHTML={{ __html: find.svg }} />
          ))}
          {stops.map((stop) => (
            <NodeMark key={stop.place.id} stop={stop} onOpen={onOpen} labelAt={stop === current ? layout?.label : undefined} />
          ))}
          {parrot && (
            <g className="lmap-buddy" pointerEvents="none">
              <svg x={parrot.px} y={parrot.py} width={parrot.size} height={parrot.size} viewBox="-16 8 280 282" dangerouslySetInnerHTML={{ __html: parrotInner("point") }} />
              <rect x={parrot.bx} y={parrot.by + 3} width={parrot.bw} height={parrot.bh} rx={16} fill={INK} />
              <rect x={parrot.bx} y={parrot.by} width={parrot.bw} height={parrot.bh} rx={16} fill="#fff" stroke={INK} strokeWidth={3} />
              <path d={`M${parrot.tail - 8} ${parrot.by + parrot.bh - 1.5} l8 11 l6 -11`} fill="#fff" stroke={INK} strokeWidth={3} strokeLinejoin="round" />
              <path d={`M${parrot.tail - 10} ${parrot.by + parrot.bh - 1.5} h18`} stroke="#fff" strokeWidth={3.5} />
              {parrot.lines.map((line, index) => (
                <text key={line} x={parrot.bx + 13} y={parrot.by + 21 + index * 16} fontFamily="Onest" fontWeight={800} fontSize={12.5} fill={INK}>{line}</text>
              ))}
            </g>
          )}
        </svg>
      </div>
    </div>
  );
}
