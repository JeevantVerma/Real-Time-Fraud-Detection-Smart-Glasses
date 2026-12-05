// DEV ONLY: local verdict overrides, for testing how the Security page renders each verdict state.
//
// Active only under `npm run dev` with VITE_DEV_OVERRIDES=1. In a production build
// `import.meta.env.DEV` is false, so every branch below is dead code and the panel chunk is never
// emitted. Overrides live in this browser's localStorage only: nothing is sent to the backend,
// and the server's records, hash chain and /sessions/verify result are never touched.
// Whenever an override is active the page shows a banner, so edited values can't pass for real ones.
import { useEffect, useMemo, useSyncExternalStore } from "react";

export const DEV_OVERRIDES = import.meta.env.DEV && import.meta.env.VITE_DEV_OVERRIDES === "1";

const KEY = "fds.devOverrides.v1";
const listeners = new Set();
let version = 0;
let lastRaw = [];

const read = () => {
  try {
    return JSON.parse(localStorage.getItem(KEY) || "{}") || {};
  } catch {
    return {};
  }
};

// { [recordId]: { verdict?, fraud_risk_score?, scores?: { [modality]: number } } }
let store = DEV_OVERRIDES ? read() : {};

const emit = () => {
  version += 1;
  listeners.forEach((fn) => fn());
};

const save = () => {
  try {
    localStorage.setItem(KEY, JSON.stringify(store));
  } catch {
    /* private window or blocked storage: overrides still apply until reload */
  }
  emit();
};

const isEmpty = (o) => !o || Object.keys(o).length === 0;

export const getOverrides = () => store;
export const getVersion = () => version;
export const activeCount = () => Object.keys(store).length;
export const getRaw = () => lastRaw;
export const subscribe = (fn) => {
  listeners.add(fn);
  return () => listeners.delete(fn);
};

// field: "verdict" | "fraud_risk_score" | ["scores", modality]
export const setOverride = (id, field, value) => {
  const cur = { ...(store[id] || {}) };
  if (Array.isArray(field)) cur.scores = { ...(cur.scores || {}), [field[1]]: value };
  else cur[field] = value;
  store = { ...store, [id]: cur };
  save();
};

export const clearOverride = (id, field) => {
  const cur = { ...(store[id] || {}) };
  if (Array.isArray(field)) {
    const scores = { ...(cur.scores || {}) };
    delete scores[field[1]];
    if (isEmpty(scores)) delete cur.scores;
    else cur.scores = scores;
  } else {
    delete cur[field];
  }
  const next = { ...store };
  if (isEmpty(cur)) delete next[id];
  else next[id] = cur;
  store = next;
  save();
};

export const clearRecord = (id) => {
  const next = { ...store };
  delete next[id];
  store = next;
  save();
};

export const resetAll = () => {
  store = {};
  save();
};

const parseScores = (raw) => {
  try {
    return JSON.parse(raw || "{}") || {};
  } catch {
    return {};
  }
};

export const applyOverrides = (records) =>
  records.map((r) => {
    const o = store[r.id];
    if (!o) return r;
    const out = { ...r, __devOverridden: true };
    if (o.verdict) out.verdict = o.verdict;
    if (typeof o.fraud_risk_score === "number") out.fraud_risk_score = o.fraud_risk_score;
    if (o.scores) out.modality_scores = JSON.stringify({ ...parseScores(r.modality_scores), ...o.scores });
    return out;
  });

// The Security page passes the server's records through this. With the flag off it returns them
// untouched; with it on it also remembers them so the panel can list the originals.
export function useDevOverrides(raw) {
  const v = useSyncExternalStore(subscribe, () => version);
  useEffect(() => {
    if (DEV_OVERRIDES) {
      lastRaw = raw;
      emit();
    }
  }, [raw]);
  // v changes whenever an override does, so the memo re-applies them.
  return useMemo(() => (DEV_OVERRIDES ? applyOverrides(raw) : raw), [raw, v]);
}
