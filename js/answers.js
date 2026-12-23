// Autosave: keeps unconfirmed answers in the browser and retries until the server has them.
import { api } from './api.js';

export function createAutosave(attemptId, { onSaving, onSaved, onError }) {
  const key = `exmify:attempt:${attemptId}`;
  let pending = {};   // {questionId: optionId|null} not yet confirmed by the server
  let busy = false, paused = false, stopped = false, retry = 0, failures = 0;
  try { pending = JSON.parse(localStorage.getItem(key)) || {}; } catch { /* backup only */ }

  function remember() {
    try {
      if (Object.keys(pending).length) localStorage.setItem(key, JSON.stringify(pending));
      else localStorage.removeItem(key);
    } catch { /* backup only */ }
  }

  async function flush() {
    if (busy || paused || stopped || !Object.keys(pending).length) return;
    clearTimeout(retry);
    busy = true;
    const batch = { ...pending };
    onSaving();
    try {
      const data = await api(`/api/attempts/${attemptId}/answers/`, { answers: batch });
      if (stopped) return;
      for (const [id, value] of Object.entries(batch)) {
        if (pending[id] === value) delete pending[id];
      }
      remember();
      failures = 0;
      onSaved(data);
    } catch (error) {
      if (stopped) return;
      onError(error);
      if (!stopped) retry = setTimeout(flush, Math.min(2000 * 2 ** failures++, 10000));
      return;
    } finally {
      busy = false;
    }
    flush(); // anything chosen while that request was in flight
  }

  return {
    pending: () => pending,
    set(id, value) { pending[id] = value; remember(); flush(); },
    flush,
    pause() { paused = true; clearTimeout(retry); },
    resume(delay = 0) { paused = false; retry = setTimeout(flush, delay); },
    stop() { stopped = true; clearTimeout(retry); pending = {}; remember(); },
  };
}
