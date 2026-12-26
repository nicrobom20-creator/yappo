import { useEffect, useRef, useState } from "react";

type Renderer = ReturnType<typeof import("./sphere").sphere>;

export function Orbit({ story = false, phase = 0 }: { story?: boolean; phase?: number }) {
  const block = useRef<HTMLDivElement>(null);
  const surface = useRef<HTMLCanvasElement>(null);
  const [still, setStill] = useState(phase);
  useEffect(() => {
    const host = block.current!, canvas = surface.current!;
    const orb = canvas.parentElement!;
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const compact = matchMedia("(max-width: 760px)");
    const scenes = story ? host.parentElement!.querySelectorAll<HTMLElement>(".p-frame") : null;
    let gone = false, visible = false, loading = false, failed = false;
    let renderer: Renderer | undefined;
    let frame = 0, last = 0, progress = phase, origin = 0, angle = 0;
    let target = 0, elevation = 0, tilt = 0, pointer = -1;
    let elapsed = 0, sampled = 0, count = 0, level = 0;
    function resize() {
      if (canvas.clientWidth > 0) renderer?.resize(canvas.clientWidth, canvas.clientHeight, level);
    }
    function position(scrolling = false) {
      if (!scenes) return;
      const scroll = -scenes[0].getBoundingClientRect().top;
      const first = scenes[0].offsetHeight;
      const second = scenes[1].offsetHeight;
      const next = Math.min(2, Math.max(0, scroll < first ? scroll / first : 1 + (scroll - first) / second));
      if (scrolling && next === progress) return;
      progress = next;
      const blend = .5 - Math.cos(progress * Math.PI) / 2;
      const wine = Math.max(0, progress - 1);
      const shift = Math.abs(progress - Math.round(progress));
      // Move the existing layer instead of recalculating the sticky section's
      // layout on every scroll. Keep the same path on wide and narrow screens.
      const x = compact.matches ? 0 : -.39 * blend * host.clientWidth;
      const y = host.clientHeight * (compact.matches ? shift * .89 : -.05 * wine);
      orb.style.transform = "translate3d(-50%,-50%,0) translate(" + x + "px," + y + "px)";
      host.style.setProperty("--wine", String(wine));
      host.style.setProperty("--violet", String(blend));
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
      // Follow the display cadence at 60 Hz and every other frame at 120 Hz.
      const delta = last ? now - last : 1000 / 60;
      if (delta < 15) return;
      last = now;
      // Downshift only after sustained pressure. Ignore isolated stalls and
      // never toggle between resolutions as the frame rate recovers.
      if (level < 2) {
        sampled += Math.min(delta, 100);
        count++;
        if (sampled >= 750) {
          if (sampled / count > 36) {
            level++;
            resize();
          }
          sampled = count = 0;
        }
      }
      const step = Math.min(delta, 50);
      elapsed += step / 1000;
      const ease = 1 - Math.exp(-step / 155);
      angle += (target - angle) * ease;
      tilt += (elevation - tilt) * ease;
      renderer.draw(elapsed, progress, angle, tilt);
      if (!host.classList.contains("p-live")) host.classList.add("p-live");
    }
    function fallback() {
      failed = true;
      host.classList.remove("p-live");
      setStill(Math.round(progress));
      cancelAnimationFrame(frame);
    }
    async function run() {
      cancelAnimationFrame(frame);
      if (gone) return;
      last = sampled = count = 0;
      position();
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
          if (gone || motion.matches || !visible || document.hidden) return;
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
        resize();
        position();
      }
    });
    size.observe(host);
    scenes?.forEach(section => size.observe(section));
    size.observe(canvas);
    // A subpixel of the sticky host can remain on screen at #calc, long
    // after the 3D object has scrolled away. Only draw the visible canvas.
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting && entry.intersectionRatio >= .01;
      void run();
    }, { threshold: .01 });
    observer.observe(canvas);
    function restore() {
      if (!renderer) return;
      failed = false;
      void run();
    }
    canvas.addEventListener("webglcontextrestored", restore);
    canvas.addEventListener("webglcontextlost", fallback);
    canvas.addEventListener("pointerdown", start);
    canvas.addEventListener("pointermove", move);
    canvas.addEventListener("lostpointercapture", stop);
    canvas.addEventListener("pointerleave", stop);
    document.addEventListener("visibilitychange", run);
    motion.addEventListener("change", run);
    const scroll = () => { if (!document.hidden) position(true); };
    if (story) window.addEventListener("scroll", scroll, { passive: true });
    position();
    return () => {
      gone = true;
      cancelAnimationFrame(frame);
      renderer?.dispose();
      observer.disconnect();
      size.disconnect();
      canvas.removeEventListener("webglcontextlost", fallback);
      canvas.removeEventListener("webglcontextrestored", restore);
      canvas.removeEventListener("pointerdown", start);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("lostpointercapture", stop);
      canvas.removeEventListener("pointerleave", stop);
      document.removeEventListener("visibilitychange", run);
      motion.removeEventListener("change", run);
      window.removeEventListener("scroll", scroll);
    };
  }, [story, phase]);
  return <div ref={block} className={story ? "p-stage" : "p-emblem"} aria-hidden="true">
    <div className="p-orb">
      <img src={"/partners-art/phase-" + still + ".webp"} alt="" draggable={false} />
      <canvas ref={surface} />
    </div>
  </div>;
}
