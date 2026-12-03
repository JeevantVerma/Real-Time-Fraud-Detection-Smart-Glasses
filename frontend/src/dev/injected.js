// DEV ONLY: lets the Security page also list the verdicts pushed from the gateway's /dev injector.
//
// Active only with VITE_DEV_OVERRIDES=1 under `npm run dev` (same switch as overrides.js), and only
// if the gateway runs with DEV_FEAT=1. The gateway address comes from VITE_DEV_GATEWAY_URL
// (default http://localhost:8080). Read-only: nothing is written to the backend, its session log or
// its audit chain, and the injected rows carry no record hash because they are not in the chain.
import { DEV_OVERRIDES } from "./overrides.js";

const GATEWAY = (import.meta.env.VITE_DEV_GATEWAY_URL || "http://localhost:8080").replace(/\/$/, "");

// The gateway's module names -> the backend's, which the dashboard's tables use.
const MODALITY = { voice: "voice_liveness", face: "face_liveness", document: "doc_authenticity", face_id: "face_id_match" };

const toRecord = (e) => {
  const evaluated = [];
  const scores = {};
  for (const [name, m] of Object.entries(e.modules || {})) {
    if (m?.checked && MODALITY[name]) {
      evaluated.push(MODALITY[name]);
      scores[MODALITY[name]] = m.score;
    }
  }
  return {
    id: e.id,
    timestamp_utc: e.timestamp,
    verdict: e.verdict,
    scenario: e.scenario,
    fraud_risk_score: e.risk_score,
    risk_level: e.risk_level,
    evaluated_modalities: JSON.stringify(evaluated),
    modality_scores: JSON.stringify(scores),
    threat_matches: JSON.stringify((e.threat_intel?.matches || []).map((m) => m.id).filter(Boolean)),
    entry_hash: null,
  };
};

export async function fetchInjected() {
  if (!DEV_OVERRIDES) return [];
  try {
    const res = await fetch(`${GATEWAY}/dev/history`);
    if (!res.ok) return [];
    const { verdicts } = await res.json();
    return (verdicts || []).map(toRecord);
  } catch {
    return []; // gateway not running or DEV_FEAT off: just the backend's records
  }
}

// Newest first, like the backend's list.
export const mergeInjected = (records, injected) =>
  injected.length ? [...injected, ...records].sort((a, b) => Date.parse(b.timestamp_utc) - Date.parse(a.timestamp_utc)) : records;
