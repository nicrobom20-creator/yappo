// Amplitude is not a pronunciation score. Only end an utterance after sustained
// sound and a pause. Keep manual stop available even without a Web Audio meter.
export function voiceActivity(pauseMs: number) {
  let runStart: number | undefined;
  let lastSound: number | undefined;
  let confirmed = false;
  let reference = 0;
  let priorLevel = 0;
  let previous: number | undefined;
  return (ms: number, rms: number | undefined) => {
    // Suspended audio contexts and timer throttling do not count as silence.
    if (rms === undefined || (previous !== undefined && ms - previous > 250)) {
      runStart = lastSound = undefined;
      confirmed = false;
      reference = priorLevel = 0;
    }
    previous = ms;
    if (rms === undefined) return false;
    // Ignore isolated clicks when estimating the speaker's loudness. A quick
    // decay would make room noise look like a new word during the pause.
    reference = Math.max(reference * .99, Math.min(.13, priorLevel, rms));
    priorLevel = rms;
    if (rms >= Math.max(.004, reference * .13)) {
      if (lastSound === undefined || ms - lastSound > 150) runStart = ms;
      lastSound = ms;
      if (runStart !== undefined && ms - runStart >= 100) confirmed = true;
    }
    return confirmed && lastSound !== undefined && ms - lastSound >= pauseMs;
  };
}
