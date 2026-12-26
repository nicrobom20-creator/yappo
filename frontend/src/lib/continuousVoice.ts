import { callVoiceActivity } from "./voiceActivity.ts";

// 20 ms frames, kept in memory only. Silence before the first syllable must
// never cost a turn, and the detector's confirmation must not eat that syllable.
const PRE_ROLL = 16;
export const MAX_PHRASE_FRAMES = 1000;
const FRAME_MS = 20;
type Sample = { pcm: Float32Array; rms: number; crossings:number; voiced: boolean };
type Decision = { kind:"start" | "discard" } | { kind:"send"; frames:Float32Array[] };

export class ContinuousVoice {
  private lead: Sample[] = [];
  private phrase: Float32Array[] = [];
  private tail = callVoiceActivity();
  private masked = 0;
  private postInterrupt = 0;
  private recovering = 0;
  private floor = .0005;
  private voiced = 0;
  private postVoice = 0;
  private high = 0;
  private low = Infinity;
  private previous = 0;
  private blockSize = 0;
  private blockEnergy = 0;
  private elapsed = 0;
  level = 0;

  get capturing() { return this.phrase.length !== 0; }

  private append({pcm, voiced, rms}: Sample) {
    this.phrase.push(pcm);
    if (voiced) {
      this.voiced++;
      if (this.previous) {
        this.high = Math.max(this.high, Math.min(this.previous, rms));
        this.low = Math.min(this.low, Math.max(this.previous, rms));
      }
      this.previous = rms;
    } else this.previous = 0;
    // Preserve the established 50 ms cadence (including its 300 ms noise window).
    let end = false;
    for (const value of pcm) {
      this.blockEnergy += value * value;
      if (++this.blockSize === 800) {
        this.elapsed += 50;
        end = this.tail(this.elapsed, Math.sqrt(this.blockEnergy / 800));
        this.blockEnergy = this.blockSize = 0;
      }
    }
    return end;
  }

  private finish(accept: boolean): Decision {
    const frames = this.phrase;
    this.phrase = [];
    this.lead = [];
    this.voiced = this.previous = this.postInterrupt = this.postVoice = 0;
    this.blockEnergy = this.blockSize = this.elapsed = 0;
    this.high = 0;
    this.low = Infinity;
    this.tail = callVoiceActivity();
    return accept ? {kind:"send", frames} : {kind:"discard"};
  }

  push(pcm: Float32Array, playing: boolean): Decision | undefined {
    let energy = 0, crossings = 0;
    for (let i=0; i<pcm.length; i++) {
      energy += pcm[i] * pcm[i];
      if (i && (pcm[i] >= 0) !== (pcm[i-1] >= 0)) crossings++;
    }
    const rms = this.level = Math.sqrt(energy / pcm.length);
    // AEC comes from the device. Demand stronger evidence during playback
    // and its trailing echo. Reject DC, very low rumble and broadband hiss.
    this.masked = playing ? 8 : Math.max(0, this.masked - 1);
    const duringReply = this.masked > 0;
    const gate = Math.max(duringReply ? .006 : .0015, Math.min(.035, this.floor * (duringReply ? 4 : 2.8)));
    const voiced = rms >= gate && crossings >= 3 && crossings < 148;
    const sample = {pcm, rms, crossings, voiced};
    if (!this.capturing) {
      if (!duringReply && !voiced) this.floor = this.floor * .9 + Math.min(.012, rms) * .1;
      this.lead.push(sample);
      if (this.lead.length > PRE_ROLL) this.lead.shift();
      if (this.recovering > 0) { this.recovering--; return; }
      if (!voiced) return;
      const required = duringReply ? 6 : 5;
      const recent = this.lead.slice(-required-1);
      const sounds = recent.filter(s => s.voiced);
      if (sounds.length < required) return;
      // A monotonous motor or a steady tone must not cut off the tutor.
      // Ignore a single loud click or dropout on top of a fan.
      const values = sounds.map(s => s.rms).sort((a,b) => a-b);
      // Some vowels keep an even volume while their pitch changes.
      const edges = sounds.map(s => s.crossings).sort((a,b) => a-b);
      const changing = values[values.length-2] > values[1] * 1.18
        || edges[edges.length-2] - edges[1] >= 5;
      if (duringReply && !changing) return;
      if (!changing && !this.lead.some(s => s.rms < gate)) return;
      for (const frame of this.lead) this.append(frame);
      this.lead = [];
      this.postInterrupt = duringReply ? 1 : 0;
      return {kind:"start"};
    }

    const end = this.append(sample);
    if (this.postInterrupt) {
      // Playback has just been stopped. A sound that vanishes with the
      // loudspeaker is not a new learner turn. Do not send it to the server.
      // Fricatives (e.g. the end of "yes") can have considerably more
      // zero crossings than a voiced onset. They may extend an existing word.
      if (++this.postInterrupt > 5 && rms > Math.max(.0018, this.floor * 2.5) && crossings >= 3) this.postVoice++;
      if (this.postInterrupt >= 16) {
        if (this.postVoice < 3) {
          this.recovering = 5;
          return this.finish(false);
        }
        this.postInterrupt = 0;
      }
    }
    if (!end && this.phrase.length < MAX_PHRASE_FRAMES) return;
    const valid = this.voiced >= 6 && this.high > this.low * 1.28
      && (this.tail.heardSpeech() || (!end && this.voiced >= 50)) && !this.postInterrupt;
    // Keep at least 160 ms of trailing audio, cutting transfer time on mobile.
    if (end && valid) {
      let silent = 0;
      for (let i=this.phrase.length-1; i>=0 && silent<50; i--) {
        if (this.phrase[i].some(v => Math.abs(v) > .001)) break;
        silent++;
      }
      if (silent > 8) this.phrase.length -= silent-8;
    }
    return this.finish(valid);
  }

  get durationMs() { return this.phrase.length * FRAME_MS; }
}
