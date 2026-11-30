import { useState, useRef } from 'react';

// Device-local storage keeps demo drafts through reloads and closing the tab.
// Blocked/full storage must never prevent the app from accepting typed input.
export function useDraftState<T>(key: string, initial: T | (() => T)) {
  const storageKey = `asha.draft.v1.${key}`;
  const [value, setValue] = useState<T>(() => {
    try {
      const stored = localStorage.getItem(storageKey) ?? sessionStorage.getItem(storageKey);
      if (stored !== null) return JSON.parse(stored) as T;
    } catch { /* Use in-memory state when storage is unavailable. */ }
    return typeof initial === 'function' ? (initial as () => T)() : initial;
  });
  const latest = useRef(value);
  const update = (next: T | ((previous: T) => T)) => {
    const resolved = typeof next === 'function' ? (next as (previous: T) => T)(latest.current) : next;
    latest.current = resolved;
    // Synchronous persistence ensures the request ID is retained before fetch.
    try { localStorage.setItem(storageKey, JSON.stringify(resolved)); } catch { /* Best effort. */ }
    setValue(resolved);
  };
  return [value, update] as const;
}

export function clearDraftStorage() {
  try {
    for (const storage of [localStorage, sessionStorage]) {
      for (const key of Object.keys(storage)) {
        if (key.startsWith('asha.draft.v1.')) storage.removeItem(key);
      }
    }
  } catch { /* Storage may be blocked. */ }
}
