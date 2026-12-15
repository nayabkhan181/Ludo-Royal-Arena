/**
 * Lightweight Web Audio API Synthesizer for Ludo Game Sound Effects
 */
class LudoAudio {
  constructor() {
    this.enabled = true;
    this.ctx = null;
  }

  _ensureCtx() {
    if (!this.enabled) return null;
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        this.ctx = new AudioCtx();
      }
    }
    if (this.ctx && this.ctx.state === 'suspended') {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  _tone(freq, duration, type = 'sine', volume = 0.08, delay = 0) {
    const ctx = this._ensureCtx();
    if (!ctx) return;
    const now = ctx.currentTime + delay;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    gain.gain.setValueAtTime(volume, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + duration);
  }

  playRoll() {
    this._tone(240, 0.06, 'triangle', 0.07, 0);
    this._tone(310, 0.06, 'triangle', 0.07, 0.07);
    this._tone(380, 0.08, 'triangle', 0.07, 0.14);
  }

  playHop() {
    this._tone(520, 0.07, 'sine', 0.06, 0);
  }

  playCapture() {
    this._tone(420, 0.12, 'sawtooth', 0.08, 0);
    this._tone(640, 0.18, 'triangle', 0.09, 0.09);
  }

  playHome() {
    this._tone(523.25, 0.12, 'sine', 0.08, 0);
    this._tone(659.25, 0.12, 'sine', 0.08, 0.1);
    this._tone(783.99, 0.22, 'sine', 0.09, 0.2);
  }

  playWin() {
    [523.25, 659.25, 783.99, 1046.5].forEach((freq, i) => {
      this._tone(freq, 0.28, 'triangle', 0.1, i * 0.11);
    });
  }
}

window.LudoAudioEngine = new LudoAudio();
