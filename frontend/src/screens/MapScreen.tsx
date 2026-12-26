import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api, haptic } from "../api";
import { NightMap } from "../components/NightMap";
import { takeUnlock } from "../lib/motion";
import { sfx } from "../lib/sound";
import { buildCities, cityOfChapter, finishedCount, lessonHref, mascotBubble, pickSectionId, viewSection, type WorldCity, type WorldStop } from "../lib/world";
import { useApp } from "../state";
import type { Chapter, PathData } from "../types";

export function MapScreen() {
  const { user } = useApp();
  const navigate = useNavigate();
  const requested = useLocation().state?.section;
  const [failed, setFailed] = useState(false);
  const [attempt, retry] = useState(0);
  const [path, setPath] = useState<PathData | null>(null);
  const [sectionId, setSectionId] = useState("");
  const [cityKey, setCityKey] = useState("");

  const mapKey = `yappo_city_${user?.id}_${user?.language}`;
  useEffect(() => {
    const controller = new AbortController();
    let disposed = false;
    const timeout = window.setTimeout(() => controller.abort(), 15000);
    setFailed(false);
    api<PathData>("/api/path", {signal: controller.signal}).then((data) => {
      if (disposed) return;
      if (!data.chapters?.length) { setFailed(true); return; }
      setPath(data);
      const saved = sessionStorage.getItem(mapKey);
      const first = data.chapters.find(ch => ch.id === requested)?.id
        || data.chapters.find(ch => ch.id === saved && ch.unlocked && !ch.complete)?.id
        || pickSectionId(data.chapters);
      setSectionId(first);
      const firstChapter = data.chapters.find((item) => item.id === first);
      if (firstChapter && user) setCityKey(cityOfChapter(user.language, firstChapter).key);
      if (sessionStorage.getItem("yappo_first_lesson") === "1") {
        sessionStorage.removeItem("yappo_first_lesson");
        const chapter = data.chapters.find((item) => item.unlocked) || data.chapters[0];
        const node = chapter?.nodes.find((item) => item.status === "current") || chapter?.nodes.find((item) => item.status !== "locked");
        if (node) onStartLesson({ id: node.id, kind: node.kind, status: node.status }, navigate);
      }
      if (takeUnlock()) {
        haptic("success");
        sfx("win");
      }
    }).catch(() => { if (!disposed) setFailed(true); }).finally(() => clearTimeout(timeout));
    return () => { disposed = true; clearTimeout(timeout); controller.abort(); };
  }, [mapKey, attempt, requested]);

  const cities = useMemo<WorldCity[]>(() => (path && user ? buildCities(user.language, path.chapters, user.premium) : []), [path, user]);
  const city = cities.find((item) => item.def.key === cityKey) || cities.find((item) => item.chapters.length > 0) || cities[0];
  const chapter: Chapter | undefined = city?.chapters.find((item) => item.id === sectionId) || city?.chapters[0];
  const section = useMemo(() => (chapter && user ? viewSection(chapter, user.language) : null), [chapter, user]);

  const pickCity = (next: WorldCity) => {
    haptic("light");
    setCityKey(next.def.key);
    const open = next.chapters.find((item) => item.unlocked && !item.complete) || next.chapters[0];
    sessionStorage.setItem(mapKey, open?.id || "");
    setSectionId(open?.id || "");
  };

  if (failed) return <div className="map-retry" role="status">
    <p>Не удалось загрузить маршрут</p>
    <button className="nw-go" onClick={() => retry(attempt+1)}>Попробовать ещё раз</button>
  </div>;
  if (!user || !path) {
    return <div className="grid min-h-dvh place-items-center text-[#9AA3D6]">Собираем мир…</div>;
  }

  return (
    <NightMap
      user={user}
      cities={cities}
      city={city}
      section={section}
      bubble={mascotBubble(user.streak, finishedCount(path))}
      onCity={pickCity}
      onResume={() => {
        const id = pickSectionId(path.chapters);
        const first = path.chapters.find(ch => ch.id === id);
        if (!first) return;
        setCityKey(cityOfChapter(user.language, first).key);
        sessionStorage.setItem(mapKey, id);
        setSectionId(id);
        window.scrollTo(0,0);
      }}
      onSection={id => { sessionStorage.setItem(mapKey, id); setSectionId(id); }}
      onStart={(stop) => onStartLesson(stop, navigate)}
    />
  );
}

function onStartLesson(stop: Pick<WorldStop, "id" | "kind" | "status">, navigate: (path: string) => void) {
  if (stop.status === "locked") return;
  haptic("light");
  navigate(lessonHref(stop));
}
