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

export const speechService = {
  // Check if browser SpeechRecognition is supported
  isSpeechRecognitionSupported: (): boolean => {
    return 'SpeechRecognition' in window || 'webkitSpeechRecognition' in window;
  },

  // Create speech recognition instance
  createRecognizer: (
    callbacks: RecognizerCallbacks,
    lang: string = 'en-IN'
  ) => {
    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      return null;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.continuous = false; // Automatically triggers onend when user pauses speaking
      recognition.interimResults = true;
      recognition.lang = lang; // 'en-IN' (Hinglish/English) or 'hi-IN' (Hindi)
      recognition.maxAlternatives = 1;

      let finalAccumulated = '';
      let lastReported = '';

      recognition.onresult = (event: any) => {
        let interim = '';
        finalAccumulated = '';

        for (let i = 0; i < event.results.length; i++) {
          const res = event.results[i];
          const text = res[0]?.transcript || '';
          if (res.isFinal) {
            finalAccumulated += text + ' ';
          } else {
            interim += text;
          }
        }

        const currentFull = (finalAccumulated + interim).trim();
        if (currentFull) {
          lastReported = currentFull;
          callbacks.onInterim(currentFull);
        }
      };

      recognition.onerror = (event: any) => {
        console.warn('SpeechRecognition error event:', event.error);
        if (event.error === 'not-allowed') {
          callbacks.onError('Microphone access block ho gaya hai. Browser address bar mein mic icon par click karke Allow karein.');
        } else if (event.error === 'no-speech') {
          // Expected when silent; do not abort
        } else if (event.error === 'audio-capture') {
          callbacks.onError('Microphone nahi mila. Device check karein.');
        } else {
          callbacks.onError(`Speech notice: ${event.error}`);
        }
      };

      recognition.onend = () => {
        const finalText = (finalAccumulated || lastReported).trim();
        if (finalText) {
          callbacks.onFinal(finalText);
        }
        callbacks.onEnd();
      };

      return recognition;
    } catch (err: any) {
      callbacks.onError(`Speech recognition error: ${err.message}`);
      return null;
    }
  },

  // Spoken audio feedback using Web Speech API synthesis
  speak: (text: string, rate: number = 1.0, onEndCallback?: () => void, language: string = 'en-IN') => {
    if (!('speechSynthesis' in window)) { onEndCallback?.(); return; }

    window.speechSynthesis.cancel(); // Stop any currently playing audio

    const cleanText = text
      .replace(/[#*`_~]/g, '')
      .replace(/₹/g, 'rupaye ')
      .replace(/\s+/g, ' ')
      .trim();

    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.rate = rate || 1.0;
    utterance.pitch = 1.0;
    utterance.lang = language;

    const voices = window.speechSynthesis.getVoices();
    const preferredVoice = voices.find((v) =>
      v.lang === language
    );
    if (preferredVoice) {
      utterance.voice = preferredVoice;
    }

    if (onEndCallback) {
      utterance.onend = () => onEndCallback();
      utterance.onerror = () => onEndCallback();
    }

    window.speechSynthesis.speak(utterance);
  },

  stopSpeaking: () => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  },
};
