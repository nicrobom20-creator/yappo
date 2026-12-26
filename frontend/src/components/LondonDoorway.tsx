import { useLayoutEffect, useRef, useState } from "react";
import { useMotionPreference } from "../lib/motion";

let playedThisVisit = false;

// The exterior is optional. The lesson and the interior behind it are ready
// independently of the connection, the MP4 decoder and autoplay permission.
export function LondonDoorway({ outside, day }: { outside: boolean; day: boolean }) {
  const { reduced } = useMotionPreference();
  const [firstVisit] = useState(() => !playedThisVisit);
  const [loaded, setLoaded] = useState(false);
  const [entered, setEntered] = useState(!outside);
  const clip = useRef<HTMLVideoElement>(null);
  const connection = (navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } }).connection;
  const animate = firstVisit && !reduced && !connection?.saveData && !connection?.effectiveType?.endsWith("2g");
  const path = day ? "/journey/doorway-day" : "/journey/doorway";

  useLayoutEffect(() => {
    if (outside || entered) return;
    const player = clip.current;
    if (!loaded || !animate || !player || player.readyState < 2) {
      setEntered(true);
      return;
    }
    let current = true;
    const finish = () => { if (current) setEntered(true); };
    // A WebView may suspend a video at any time. Never wait for its ended event.
    const timeout = window.setTimeout(finish, 570);
    player.play().catch(finish);
    return () => {
      current = false;
      window.clearTimeout(timeout);
      player.pause();
    };
  }, [outside, entered, loaded, animate]);

  if (entered) return null;
  return <div className={`london-doorway${outside ? "" : " entering"}${day ? " day" : ""}`} hidden={!loaded}>
    <img alt="" src={path + ".webp"} decoding="async"
      onLoad={() => setLoaded(true)} onError={() => setEntered(true)} />
    {loaded && animate && <video ref={clip} muted playsInline preload="auto"
      src={path + ".mp4"} onPlaying={e => {
        playedThisVisit = true;
        e.currentTarget.style.opacity = "1";
      }} />}
  </div>;
}
