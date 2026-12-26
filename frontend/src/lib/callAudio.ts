export const turnType = "application/x-yappo-turn";
export type ReplyAudio = { response: Response; cancel: () => void };

// The first LF terminates a single UTF-8 JSON object. A packet can contain
// part of that line, the whole line, or both the line and the first MP3 frames.
export async function splitTurn(response: Response, cancel: () => void) {
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let line = "", size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) throw new Error("Связь прервалась до ответа.");
      const index = value.indexOf(10);
      size += index < 0 ? value.length : index;
      if (size > 65536) throw new Error("Слишком длинный ответ.");
      if (index < 0) {
        line += decoder.decode(value, {stream:true});
        continue;
      }
      const data = JSON.parse(line + decoder.decode(value.subarray(0,index)));
      const audio = new ReadableStream<Uint8Array>({
        start(controller) {
          if (value.length > index + 1) controller.enqueue(value.subarray(index + 1));
        },
        async pull(controller) {
          const next = await reader.read();
          if (next.done) controller.close();
          else controller.enqueue(next.value);
        },
        cancel() { return reader.cancel().catch(() => undefined); },
      });
      return {data, audio: {response:new Response(audio, {headers:{"Content-Type":"audio/mpeg"}}), cancel}};
    }
  } catch (error) {
    void reader.cancel().catch(() => undefined);
    throw error;
  }
}

// MediaSource can start playing before the last MP3 frame arrives. WebViews
// without the MPEG parser use the same private POST and play a complete Blob.
export async function callAudio(text: string, lang: string, voice: "female" | "male", signal: AbortSignal, reply?: ReplyAudio) {
  const base = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");
  const response = reply?.response ?? await fetch(base + "/api/tts?stream=1", {
    method: "POST", signal, body: JSON.stringify({ text, lang, voice }), cache: "no-store",
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + localStorage.getItem("yappo_token") }
  });
  if (!response.ok) throw new Error("audio");
  const type = "audio/mpeg";
  const managed = (window as Window & {ManagedMediaSource?: typeof MediaSource}).ManagedMediaSource;
  const Source = window.MediaSource?.isTypeSupported?.(type) ? window.MediaSource
    : managed?.isTypeSupported?.(type) ? managed : undefined;
  if (!response.body || !response.headers.get("content-type")?.startsWith(type) || !Source) {
    const media = await response.blob();
    if (!media.size) throw new Error("audio");
    return { media };
  }

  const media = new Source();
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
  return { media, close, managed:Source===managed };
}
