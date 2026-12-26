// A quiet room can let us follow soft syllables down to about -58 dBFS.
// The stronger onset gate stays in place until adjacent readings establish
// a lower noise level. A single dropout cannot enable the sensitive gate.
const SOFT_GATE = .00125;
const DEFAULT_GATE = .004;

// Keep the full thinking pause unless we have evidence of a fluent answer.
// Only a clearly audible phrase followed by a quiet tail gets the shortest wait.
export function callVoiceActivity() {
  return voiceActivity(850, 600, 400);
}

// Amplitude is not a pronunciation score. Only end an utterance after sustained
// sound and a pause. Keep manual stop available even without a Web Audio meter.
export function voiceActivity(pauseMs: number, fluentPauseMs = pauseMs, clearPauseMs = fluentPauseMs) {
  let runStart: number | undefined;
  let lastSound: number | undefined;
  let confirmed = false;
  let reference = 0;
  let priorLevel = 0;
  let previous: number | undefined;
  let voicedMs = 0;
  let clearMs = 0;
  let quietFrames = 0;
  let heard = false;
  let hesitated = false;
  const recent: number[] = [];
  let floor = 0;
  let room = Infinity;
  const update = (ms: number, rms: number | undefined) => {
    // Suspended audio contexts and timer throttling do not count as silence.
    if (rms === undefined || (previous !== undefined && ms - previous > 250)) {
      runStart = lastSound = undefined;
      confirmed = false;
      reference = priorLevel = 0;
      voicedMs = clearMs = quietFrames = 0;
      hesitated = heard = false;
      recent.length = 0;
      floor = 0;
      room = Infinity;
    }
    previous = ms;
    if (rms === undefined) return false;
    if (recent.length) room = Math.min(room, Math.max(rms, priorLevel));
    // Ignore isolated clicks when estimating the speaker's loudness. A quick
    // decay would make room noise look like a new word during the pause.
    reference = Math.max(reference * .99, Math.min(.13, priorLevel, rms));
    // A recorder timeout by itself is not a reason to upload a hands-free
    // clip. Look for a sustained sound and a change over two readings, not
    // the initial silence before the microphone opens or a single dropout.
    if (confirmed && Math.max(priorLevel, rms) < reference * .6) heard = true;
    quietFrames = rms < SOFT_GATE ? quietFrames + 1 : 0;
    priorLevel = rms;
    // A fan or traffic can be louder than a fixed silence threshold. Only
    // learn a stable background below an already confirmed, stronger signal.
    recent.push(rms);
    if (recent.length > 6) recent.shift();
    if (recent.length === 6 && confirmed) {
      const high = Math.max(...recent);
      const low = Math.min(...recent);
      if (high <= .025 && high <= low * 1.4 && high < reference * .44) {
        floor = high * 1.35;
        lastSound = Math.min(lastSound ?? ms, ms - 300);
      }
    }
    // A loud first word can be much louder than the rest of the sentence.
    // Measure the background separately from the loudest word.
    const threshold = Math.max(SOFT_GATE, Math.min(DEFAULT_GATE, room * 2.5), Math.min(reference * .55, floor));
    if (rms >= threshold) {
      if (lastSound !== undefined) {
        const gap = ms - lastSound;
        if (confirmed && gap >= 150 && rms < reference * .44) {
          // A new, quieter word after a pause is not the previous word's hum.
          reference = floor = 0;
          recent.length = 0;
        }
        if (confirmed && gap >= 350) hesitated = true;
        if (gap <= 100) {
          voicedMs += gap;
          if (rms >= DEFAULT_GATE * 2) clearMs += gap;
        }
      }
      if (lastSound === undefined || ms - lastSound > 150) runStart = ms;
      lastSound = ms;
      if (runStart !== undefined && ms - runStart >= 100) confirmed = true;
    }
    // Keep room for a learner to finish a short or hesitant phrase. Only
    // accelerate sustained speech when the input has actually gone quiet.
    const fluent = voicedMs >= 1000 && !hesitated && rms < Math.max(.002, reference * .09);
    // Consecutive readings guard against a stalled UI timer or a quiet final
    // syllable being mistaken for several hundred milliseconds of silence.
    const clear = fluent && clearMs >= 600 && quietFrames >= 7;
    const pause = clear ? clearPauseMs : fluent ? fluentPauseMs : pauseMs;
    return confirmed && lastSound !== undefined && ms - lastSound >= pause;
  };
  return Object.assign(update, { heardSpeech: () => heard });
}
