// Amplitude is not a pronunciation score. Only end an utterance after sustained
// sound and a pause. Keep manual stop available even without a Web Audio meter.
export function voiceActivity(pauseMs: number, fluentPauseMs = pauseMs) {
  let runStart: number | undefined;
  let lastSound: number | undefined;
  let confirmed = false;
  let reference = 0;
  let priorLevel = 0;
  let previous: number | undefined;
  let voicedMs = 0;
  let hesitated = false;
  return (ms: number, rms: number | undefined) => {
    // Suspended audio contexts and timer throttling do not count as silence.
    if (rms === undefined || (previous !== undefined && ms - previous > 250)) {
      runStart = lastSound = undefined;
      confirmed = false;
      reference = priorLevel = 0;
      voicedMs = 0;
      hesitated = false;
    }
    previous = ms;
    if (rms === undefined) return false;
    // Ignore isolated clicks when estimating the speaker's loudness. A quick
    // decay would make room noise look like a new word during the pause.
    reference = Math.max(reference * .99, Math.min(.13, priorLevel, rms));
    priorLevel = rms;
    if (rms >= Math.max(.004, reference * .16)) {
      if (lastSound !== undefined) {
        const gap = ms - lastSound;
        if (confirmed && gap >= 350) hesitated = true;
        if (gap <= 100) voicedMs += gap;
      }
      if (lastSound === undefined || ms - lastSound > 150) runStart = ms;
      lastSound = ms;
      if (runStart !== undefined && ms - runStart >= 100) confirmed = true;
    }
    // Keep room for a learner to finish a short or hesitant phrase. Only
    // accelerate sustained speech when the input has actually gone quiet.
    const fluent = voicedMs >= 1000 && !hesitated && rms < Math.max(.002, reference * .09);
    return confirmed && lastSound !== undefined && ms - lastSound >= (fluent ? fluentPauseMs : pauseMs);
  };
}
