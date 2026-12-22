import { useEffect, useRef, useState } from "react";

type Renderer = ReturnType<typeof import("./sphere").sphere>;

export function Orbit({ story = false, phase = 0 }: { story?: boolean; phase?: number }) {
  const block = useRef<HTMLDivElement>(null);
  const surface = useRef<HTMLCanvasElement>(null);
  const [still, setStill] = useState(phase);
  useEffect(() => {
    const host = block.current!, canvas = surface.current!;
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const compact = matchMedia("(max-width: 760px)");
    const scenes = story ? host.parentElement!.querySelectorAll<HTMLElement>(".p-frame") : null;
    let gone = false, visible = false, loading = false, failed = false;
    let renderer: Renderer | undefined;
    let frame = 0, last = 0, progress = phase, origin = 0, angle = 0;
    let target = 0, elevation = 0, tilt = 0, pointer = -1;
    function resize() {
      if (canvas.clientWidth > 0) renderer?.resize(canvas.clientWidth, canvas.clientHeight);
    }
    function position() {
      if (!scenes) return;
      const scroll = -scenes[0].getBoundingClientRect().top;
      const first = scenes[0].offsetHeight;
      const second = scenes[1].offsetHeight;
      progress = Math.min(2, Math.max(0, scroll < first ? scroll / first : 1 + (scroll - first) / second));
      const blend = .5 - Math.cos(progress * Math.PI) / 2;
      host.style.setProperty("--center", compact.matches ? "50%" : (68 - 39 * blend) + "%");
      host.style.setProperty("--wine", String(Math.max(0, progress - 1)));
      host.style.setProperty("--violet", String(blend));
      const shift = Math.abs(progress - Math.round(progress));
      host.style.setProperty("--drop", (shift * 89) + "%");
      scenes.forEach((section, index) => {
        const distance = Math.abs(progress - index);
        const fade = Math.max(0, Math.min(1, (distance - .12) / .31));
        const opacity = compact.matches || motion.matches ? 1 : 1 - fade;
        section.style.opacity = String(opacity);
        section.classList.toggle("p-away", opacity === 0);
        section.style.setProperty("--shade", String(fade));
      });
      if (!renderer || failed) setStill(Math.round(progress));
    }
    function tick(now: number) {
      if (!renderer || gone || !visible || document.hidden || failed) return;
      if (motion.matches) { void run(); return; }
      frame = requestAnimationFrame(tick);
      if (now - last < 1000 / 40) return;
      last = now;
      angle += (target - angle) * .14;
      tilt += (elevation - tilt) * .14;
      renderer.draw(now / 1000, progress, angle, tilt);
      host.classList.add("p-live");
    }
    function fallback() {
      failed = true;
      host.classList.remove("p-live");
      setStill(Math.round(progress));
      cancelAnimationFrame(frame);
    }
    async function run() {
      cancelAnimationFrame(frame);
      position();
      if (gone) return;
      if (motion.matches) {
        host.classList.remove("p-live");
        renderer?.dispose();
        renderer = undefined;
        setStill(Math.round(progress));
        return;
      }
      if (loading || !visible || document.hidden || failed) return;
      if (!renderer) {
        loading = true;
        try {
          const { sphere } = await import("./sphere");
          if (gone || motion.matches || !visible) return;
          renderer = sphere(canvas);
          resize();
        } catch { fallback(); return; }
        finally { loading = false; }
      }
      frame = requestAnimationFrame(tick);
    }
    function start(e: PointerEvent) {
      if (!renderer) return;
      pointer = e.pointerId;
      canvas.setPointerCapture(pointer);
      origin = e.clientX - target * 95;
    }
    function move(e: PointerEvent) {
      if (pointer === e.pointerId) target = (e.clientX - origin) / 95;
      elevation = (e.offsetY / canvas.clientHeight - .5) * 2;
    }
    function stop() { pointer = -1; elevation = 0; }
    const size = new ResizeObserver(() => {
      // WebViews can update CSS without firing a MediaQueryList change event.
      if ((motion.matches && renderer) || (!motion.matches && !renderer && !failed)) {
        void run();
      } else {
        position();
        resize();
      }
    });
    size.observe(host);
    scenes?.forEach(section => size.observe(section));
    size.observe(canvas);
    const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; void run(); });
    observer.observe(host);
    canvas.addEventListener("webglcontextlost", fallback);
    canvas.addEventListener("pointerdown", start);
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("lostpointercapture", stop);
    canvas.addEventListener("pointerleave", stop);
    document.addEventListener("visibilitychange", run);
    motion.addEventListener("change", run);
    if (story) window.addEventListener("scroll", position, { passive: true });
    position();
    return () => {
      gone = true;
      cancelAnimationFrame(frame);
      renderer?.dispose();
      observer.disconnect();
      size.disconnect();
      canvas.removeEventListener("webglcontextlost", fallback);
      canvas.removeEventListener("pointerdown", start);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("lostpointercapture", stop);
      canvas.removeEventListener("pointerleave", stop);
      document.removeEventListener("visibilitychange", run);
      motion.removeEventListener("change", run);
      window.removeEventListener("scroll", position);
    };
  }, [story, phase]);
  return <div ref={block} className={story ? "p-stage" : "p-emblem"} aria-hidden="true">
    <div className="p-orb">
      <img src={"/partners-art/phase-" + still + ".webp"} alt="" draggable={false} />
      <canvas ref={surface} />
    </div>
  </div>;
}
