// The node's output stays silent. Batch the render quanta before crossing
// to the UI thread, reusing one buffer on the real-time thread.
class CallInput extends AudioWorkletProcessor {
  constructor() {
    super();
    this.block = new Float32Array(Math.ceil(sampleRate / 50));
    this.used = 0;
    this.live = true;
    this.port.onmessage = () => { this.live = false; };
  }

  process(inputs) {
    if (!this.live) return false;
    const channel = inputs[0]?.[0];
    if (channel) {
      for (let i = 0; i < channel.length; i++) {
        this.block[this.used++] = channel[i];
        if (this.used === this.block.length) {
          this.port.postMessage(this.block);
          this.used = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("yappo-call-input", CallInput);
