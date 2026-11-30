import { getSpeechRate } from './preferences';
import { API_BASE } from './api';
// Speech synthesis & browser speech recognition + audio recording fallback service

export interface RecognizerCallbacks {
  onInterim: (transcript: string) => void;
  onFinal: (transcript: string) => void;
  onError: (error: string) => void;
  onEnd: () => void;
}

// Encodes raw Float32Array PCM samples into standard 16-bit Mono WAV Blob
export function encodeWAV(samples: Float32Array, sampleRate: number): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);

  // RIFF header
  writeString(view, 0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  writeString(view, 8, 'WAVE');

  // fmt subchunk
  writeString(view, 12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // Linear PCM
  view.setUint16(22, 1, true); // Mono channel
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true); // 16 bits per sample

  // data subchunk
  writeString(view, 36, 'data');
  view.setUint32(40, samples.length * 2, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i++, offset += 2) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true);
  }

  return new Blob([buffer], { type: 'audio/wav' });
}

function writeString(view: DataView, offset: number, string: string) {
  for (let i = 0; i < string.length; i++) {
    view.setUint8(offset + i, string.charCodeAt(i));
  }
}

// Browser Audio Recorder for direct microphone recording and live audio volume levels
export class BrowserAudioRecorder {
  private mediaStream: MediaStream | null = null;
  private audioContext: AudioContext | null = null;
  private processor: ScriptProcessorNode | null = null;
  private input: MediaStreamAudioSourceNode | null = null;
  private recordedSamples: Float32Array[] = [];
  private sampleRate: number = 16000;
  private onVolumeChange?: (volume: number) => void;

  async start(onVolumeChange?: (volume: number) => void): Promise<boolean> {
    try {
      this.onVolumeChange = onVolumeChange;
      this.recordedSamples = [];

      this.mediaStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
        },
      });

      const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
      this.audioContext = new AudioCtx();
      this.sampleRate = this.audioContext.sampleRate;

      this.input = this.audioContext.createMediaStreamSource(this.mediaStream);
      this.processor = this.audioContext.createScriptProcessor(4096, 1, 1);

      this.processor.onaudioprocess = (e) => {
        const inputData = e.inputBuffer.getChannelData(0);
        this.recordedSamples.push(new Float32Array(inputData));

        if (this.onVolumeChange) {
          let sum = 0;
          for (let i = 0; i < inputData.length; i++) {
            sum += inputData[i] * inputData[i];
          }
          const rms = Math.sqrt(sum / inputData.length);
          const vol = Math.min(100, Math.round(rms * 350));
          this.onVolumeChange(vol);
        }
      };

      this.input.connect(this.processor);
      this.processor.connect(this.audioContext.destination);
      return true;
    } catch (err: any) {
      console.warn('BrowserAudioRecorder start failed:', err);
      return false;
    }
  }

  stop(): Blob | null {
    if (this.processor && this.input) {
      try {
        this.processor.disconnect();
        this.input.disconnect();
      } catch (e) {}
    }
    if (this.audioContext && this.audioContext.state !== 'closed') {
      try {
        this.audioContext.close();
      } catch (e) {}
    }
    if (this.mediaStream) {
      this.mediaStream.getTracks().forEach((t) => t.stop());
    }

    if (this.recordedSamples.length === 0) return null;

    let totalLength = 0;
    for (const chunk of this.recordedSamples) {
      totalLength += chunk.length;
    }
    const merged = new Float32Array(totalLength);
    let offset = 0;
    for (const chunk of this.recordedSamples) {
      merged.set(chunk, offset);
      offset += chunk.length;
    }

    return encodeWAV(merged, this.sampleRate);
  }
}

let playbackGeneration = 0;
let cloudRequest: AbortController | null = null;
let audio: HTMLAudioElement | null = null;
let audioUrl: string | null = null;
let cloudConfigured: boolean | undefined;
let cloudRetryAfter = 0;

function stopPlayback() {
  playbackGeneration++;
  cloudRequest?.abort();
  cloudRequest = null;
  audio?.pause();
  audio = null;
  if (audioUrl) URL.revokeObjectURL(audioUrl);
  audioUrl = null;
  window.speechSynthesis?.cancel();
}

export const speechService = {
  isSpeechRecognitionSupported: () => 'SpeechRecognition' in window || 'webkitSpeechRecognition' in window,
  createRecognizer: (callbacks: RecognizerCallbacks, lang = 'en-IN') => {
    const Recognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!Recognition) return null;
    try {
      const recognition = new Recognition();
      recognition.continuous = false;
      recognition.interimResults = true;
      recognition.lang = lang;
      recognition.maxAlternatives = 1;
      let finalText = '';
      let failed = false;
      recognition.onresult = (event: any) => {
        finalText = '';
        let interim = '';
        for (let i = 0; i < event.results.length; i++) {
          const text = event.results[i][0]?.transcript || '';
          if (event.results[i].isFinal) finalText += text + ' ';
          else interim += text;
        }
        callbacks.onInterim((finalText + interim).trim());
      };
      recognition.onerror = (event: any) => {
        failed = true;
        if (event.error === 'aborted') return;
        const messages: Record<string, string> = {
          'not-allowed': 'Mic ki ijazat nahi mili. Browser mein microphone Allow karein, ya type karein.',
          'audio-capture': 'Mic nahi mila. Phone ka mic check karein, ya type karein.',
          'no-speech': 'Awaaz nahi sunai di. Mic dabakar phir boliye.',
          'network': 'Awaaz samajhne ke liye internet chahiye. Phir koshish karein, ya type karein.',
        };
        callbacks.onError(messages[event.error] || 'Awaaz saaf nahi aayi. Phir boliye, ya type karein.');
      };
      recognition.onend = () => {
        // Only final recognition can trigger the optional hands-free submission.
        if (finalText.trim() && !failed) callbacks.onFinal(finalText.trim());
        callbacks.onEnd();
      };
      return recognition;
    } catch {
      callbacks.onError('Mic nahi khul paya. Phir koshish karein, ya type karein.');
      return null;
    }
  },
  speak: (text: string, rate = 1, onEnd?: () => void, language = 'Hinglish') => {
    stopPlayback();
    const generation = playbackGeneration;
    let ended = false;
    const done = () => { if (!ended && generation === playbackGeneration) { ended = true; onEnd?.(); } };
    const locale = language === 'English' || language === 'en-IN' ? 'en-IN' : 'hi-IN';
    if (rate === 1) rate = getSpeechRate();
    const cleanText = text.replace(/[#*`_~]/g, '').replace(/₹/g, locale === 'hi-IN' ? ' रुपये ' : ' rupees ').trim();
    const browserSpeak = () => {
      if (generation !== playbackGeneration) return;
      if (!('speechSynthesis' in window)) { done(); return; }
      const utterance = new SpeechSynthesisUtterance(cleanText);
      utterance.lang = locale;
      utterance.rate = Math.max(0.5, Math.min(1.5, rate));
      const voice = window.speechSynthesis.getVoices().find(voice => voice.lang === locale);
      if (voice) utterance.voice = voice;
      utterance.onend = done;
      utterance.onerror = done;
      window.speechSynthesis.speak(utterance);
    };
    void (async () => {
      cloudRequest = new AbortController();
      const controller = cloudRequest;
      const signal = controller.signal;
      const timeout = window.setTimeout(() => controller.abort(), 6000);
      try {
        if (cloudConfigured === undefined) {
          const response = await fetch(`${API_BASE}/voice/capabilities`, { signal });
          cloudConfigured = response.ok && (await response.json()).cloud_speech_configured;
        }
        if (!cloudConfigured || Date.now() < cloudRetryAfter) { browserSpeak(); return; }
        const response = await fetch(`${API_BASE}/voice/speak`, {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
          body: JSON.stringify({ text: cleanText.slice(0, 1800), language: locale === 'en-IN' ? 'English' : 'Hindi', rate }),
        });
        if (!response.ok) { cloudRetryAfter = Date.now() + 60000; throw new Error('Use browser speech'); }
        const blob = await response.blob();
        if (generation !== playbackGeneration) return;
        audioUrl = URL.createObjectURL(blob);
        audio = new Audio(audioUrl);
        audio.onended = () => { if (audioUrl) URL.revokeObjectURL(audioUrl); audioUrl = null; done(); };
        audio.onerror = () => browserSpeak();
        await audio.play();
      } catch {
        browserSpeak();
      } finally {
        window.clearTimeout(timeout);
      }
    })();
  },
  stopSpeaking: stopPlayback,
};
