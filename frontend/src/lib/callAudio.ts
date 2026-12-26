// MediaSource can start playing before the last MP3 frame arrives. WebViews
// without the MPEG parser use the same private POST and play a complete Blob.
export async function callAudio(text: string, lang: string, voice: "female" | "male", signal: AbortSignal) {
  const base = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
  const response = await fetch(base + "/api/tts?stream=1", {
    method: "POST", signal, body: JSON.stringify({ text, lang, voice }), cache: "no-store",
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + localStorage.getItem("yappo_token") }
  });
  if (!response.ok) throw new Error("audio");
  const type = "audio/mpeg";
  if (!response.body || !response.headers.get("content-type")?.startsWith(type)
      || !window.MediaSource?.isTypeSupported?.(type)) return { media: await response.blob() };

  const media = new MediaSource();
  const reader = response.body.getReader();
  let stopped = false;
  const close = () => {
    stopped = true;
    void reader.cancel().catch(() => undefined);
    signal.removeEventListener("abort", close);
    media.removeEventListener("sourceopen", open);
  };
  function open() {
    try {
      const buffer = media.addSourceBuffer(type);
      const pump = async () => {
        if (stopped) return;
        try {
          const { value, done } = await reader.read();
          if (stopped || media.readyState !== "open") return;
          if (done) media.endOfStream();
          else buffer.appendBuffer(value);
        } catch { fail(); }
      };
      buffer.addEventListener("updateend", pump);
      void pump();
    } catch { fail(); }
  }
  function fail() {
    if (stopped) return;
    close();
    if (media.readyState === "open") {
      try { media.endOfStream("network"); } catch { /* detached by the player */ }
    }
  }
  media.addEventListener("sourceopen", open, { once: true });
  signal.addEventListener("abort", close, { once: true });
  if (signal.aborted) close();
  return { media, close };
}
