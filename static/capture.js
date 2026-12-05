class Capture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frame = new Int16Array(1600);
    this.used = 0;
    this.active = true;
    this.port.onmessage = () => {
      this.active = false;
      if (this.used) this.port.postMessage(this.frame.slice(0, this.used).buffer);
      this.port.postMessage("stop");
    };
  }
  process(inputs) {
    if (!this.active) return false;
    for (const sample of inputs[0][0] || []) {
      this.frame[this.used++] = Math.round(Math.max(-1, Math.min(1, sample)) * 32767);
      if (this.used === this.frame.length) {
        this.port.postMessage(this.frame.buffer, [this.frame.buffer]);
        this.frame = new Int16Array(1600);
        this.used = 0;
      }
    }
    return true;
  }
}
registerProcessor("pcm-capture", Capture);
