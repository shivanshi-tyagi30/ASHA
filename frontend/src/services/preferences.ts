import { useSyncExternalStore } from 'react';

export type Language = 'Hindi' | 'English' | 'Hinglish';
const key = 'asha.language';
let memory: Language = 'Hinglish';
let chosenInMemory = false;
const listeners = new Set<() => void>();
export function getLanguage(): Language {
  try {
    const value = localStorage.getItem(key);
    if (value === 'Hindi' || value === 'English' || value === 'Hinglish') return value;
  } catch { /* Keep local preferences usable if browser storage is blocked. */ }
  return memory;
}
export function setLanguage(language: Language) {
  memory = language;
  chosenInMemory = true;
  try { localStorage.setItem(key, language); } catch { /* In-memory fallback. */ }
  listeners.forEach(listener => listener());
}
export function useLanguage() {
  const language = useSyncExternalStore(listener => { listeners.add(listener); return () => { listeners.delete(listener); }; }, getLanguage);
  return [language, setLanguage] as const;
}
export function words(language: Language, english: string, hindi: string, hinglish: string) {
  return language === 'English' ? english : language === 'Hindi' ? hindi : hinglish;
}

export function hasLanguagePreference() {
  try { return chosenInMemory || localStorage.getItem(key) !== null; } catch { return chosenInMemory; }
}
export function setSpeechRate(rate: number) {
  if (!Number.isFinite(rate) || rate < 0.5 || rate > 1.5) return;
  try { localStorage.setItem('asha.speechRate', String(rate)); } catch { /* Optional preference. */ }
}
export function getSpeechRate() {
  try {
    const rate = Number(localStorage.getItem('asha.speechRate'));
    if (rate >= 0.5 && rate <= 1.5) return rate;
  } catch { /* Use normal speed. */ }
  return 1;
}
