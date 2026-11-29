/* eslint-disable @typescript-eslint/no-explicit-any */
// TtsService: speaks the backend's fixed-template replies with the browser's SpeechSynthesis.
// SpeechService: browser Web Speech API fallback (Chrome / Brave). The primary input is Wispr Flow,
// which types into the always-focused text box in the page (see page.tsx).
import { API, type Lang } from "./api";

export const ttsLocale = (lang: Lang) => (lang === "en" ? "en-IN" : "hi-IN");
export const sttLocale = (lang: Lang) => (lang === "en" ? "en-IN" : "hi-IN");

export class TtsService {
  private current: SpeechSynthesisUtterance | null = null;

  get available() {
    return typeof window !== "undefined" && "speechSynthesis" in window;
  }

  /** First user tap must call this so later speech is allowed. */
  unlock() {
    if (!this.available) return;
    const u = new SpeechSynthesisUtterance(" ");
    u.volume = 0;
    window.speechSynthesis.speak(u);
  }

  private pickVoice(locale: string): SpeechSynthesisVoice | undefined {
    const voices = window.speechSynthesis.getVoices();
    const prefix = locale.split("-")[0];
    return voices.find((v) => v.lang === locale) ?? voices.find((v) => v.lang.startsWith(prefix));
  }

  private audio: HTMLAudioElement | null = null;
  private audioDone: (() => void) | null = null;
  private serverVoice = true; // local Piper voice on the backend; turned off after a failure

  /** Hindi / Hinglish: local Piper voice (natural Indian Hindi). Resolves false if it could not play. */
  private async speakServer(text: string, lang: Lang): Promise<boolean> {
    if (!this.serverVoice || lang === "en") return false;
    try {
      const r = await fetch(`${API}/api/tts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, lang }),
      });
      if (!r.ok) {
        if (r.status === 503) this.serverVoice = false; // not installed: use the browser voice from now on
        return false;
      }
      const url = URL.createObjectURL(await r.blob());
      const a = new Audio(url);
      this.audio = a;
      await new Promise<void>((resolve, reject) => {
        this.audioDone = resolve; // Stop must also release the waiting conversation
        a.onended = () => resolve();
        a.onerror = () => reject(new Error("audio"));
        a.play().catch(reject);
      });
      URL.revokeObjectURL(url);
      return true;
    } catch {
      return false;
    }
  }

  async speak(text: string, locale: string, lang: Lang = "hinglish"): Promise<void> {
    if (!text) return;
    if (await this.speakServer(text, lang)) return;
    return this.speakBrowser(text, locale);
  }

  private speakBrowser(text: string, locale: string): Promise<void> {
    return new Promise((resolve) => {
      if (!this.available || !text) return resolve();
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(text);
      u.lang = locale;
      u.rate = 0.9; // slightly slower for elderly listeners
      const v = this.pickVoice(locale);
      if (v) u.voice = v;
      let done = false;
      const finish = () => {
        if (!done) {
          done = true;
          resolve();
        }
      };
      u.onend = finish;
      u.onerror = finish;
      this.current = u;
      window.speechSynthesis.speak(u);
      // Chrome can silently drop onend for long utterances; never hang the conversation. But never cut speech
      // short either: only give up once the synthesiser has actually stopped speaking.
      const guard = () => {
        if (done) return;
        if (window.speechSynthesis.speaking || window.speechSynthesis.pending) return void setTimeout(guard, 600);
        finish();
      };
      setTimeout(guard, Math.max(3000, text.length * 120));
    });
  }

  stop() {
    if (this.audio) {
      this.audio.pause();
      this.audio = null;
    }
    this.audioDone?.();
    this.audioDone = null;
    if (this.available) window.speechSynthesis.cancel();
  }
}

type Handlers = {
  onResult: (text: string, confidence: number | null) => void;
  onEnd: () => void;
  onError: (code: string) => void;
};

export class SpeechService {
  private rec: any = null;
  private timer: ReturnType<typeof setTimeout> | null = null;

  get available() {
    return typeof window !== "undefined" && !!((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition);
  }

  /** Listen once, for at most `windowMs` (the 10 second resume window). */
  start(locale: string, h: Handlers, windowMs = 10000) {
    if (!this.available) return h.onError("unsupported");
    this.stop();
    const Ctor = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    const rec = new Ctor();
    rec.lang = locale;
    rec.interimResults = false;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    let gotResult = false;
    rec.onresult = (e: any) => {
      const r = e.results[e.results.length - 1];
      if (!r.isFinal) return;
      gotResult = true;
      const alt = r[0];
      const conf = typeof alt.confidence === "number" && alt.confidence > 0 ? alt.confidence : null;
      h.onResult(alt.transcript, conf);
    };
    rec.onerror = (e: any) => {
      if (e.error !== "no-speech" && e.error !== "aborted") h.onError(e.error);
    };
    rec.onend = () => {
      this.clearTimer();
      if (this.rec === rec) this.rec = null;
      if (!gotResult) h.onEnd();
    };
    this.rec = rec;
    this.timer = setTimeout(() => this.stop(), windowMs);
    try {
      rec.start();
    } catch {
      h.onError("start-failed");
    }
  }

  private clearTimer() {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
  }

  get active() {
    return this.rec !== null;
  }

  stop() {
    this.clearTimer();
    if (this.rec) {
      try {
        this.rec.abort();
      } catch {}
      this.rec = null;
    }
  }
}


/**
 * Barge-in: while the assistant is talking, watch the microphone for the person's voice. Echo cancellation is
 * requested so the assistant's own speaker output is mostly removed; a sustained, clearly louder sound counts as
 * the person speaking. Best with headphones or a quiet room.
 */
export class BargeIn {
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private analyser: AnalyserNode | null = null;
  private raf = 0;
  private over = 0;

  get ready() {
    return this.analyser !== null;
  }

  /** Call from a user gesture (Start button) after mic permission is granted. */
  async open(): Promise<boolean> {
    if (this.ready) return true;
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      const Ctx = (window as any).AudioContext || (window as any).webkitAudioContext;
      this.ctx = new Ctx();
      const src = this.ctx!.createMediaStreamSource(this.stream);
      this.analyser = this.ctx!.createAnalyser();
      this.analyser.fftSize = 1024;
      src.connect(this.analyser);
      return true;
    } catch {
      return false;
    }
  }

  watch(onVoice: () => void) {
    if (!this.analyser) return;
    this.unwatch();
    const buf = new Float32Array(this.analyser.fftSize);
    let last = performance.now();
    this.over = 0;
    const tick = () => {
      if (!this.analyser) return;
      this.analyser.getFloatTimeDomainData(buf);
      let sum = 0;
      for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
      const rms = Math.sqrt(sum / buf.length);
      const now = performance.now();
      this.over = rms > 0.08 ? this.over + (now - last) : Math.max(0, this.over - (now - last));
      last = now;
      if (this.over > 350) {
        this.unwatch();
        onVoice();
        return;
      }
      this.raf = requestAnimationFrame(tick);
    };
    this.raf = requestAnimationFrame(tick);
  }

  unwatch() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = 0;
  }

  close() {
    this.unwatch();
    this.stream?.getTracks().forEach((t) => t.stop());
    this.ctx?.close().catch(() => {});
    this.stream = null;
    this.ctx = null;
    this.analyser = null;
  }
}
