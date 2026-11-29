// The four wearer-facing verdicts from the backend's fusion (utils/scoring.py).
// Colour is the only place the dashboard uses hue, and each one means a verdict.
export const VERDICTS = {
  TRUSTED: { label: "Trusted", short: "Trusted", hex: "#4cc38a", text: "text-trusted", dot: "bg-trusted" },
  NEEDS_SECONDARY_VERIFICATION: {
    label: "Needs secondary verification",
    short: "Secondary check",
    hex: "#e2a336",
    text: "text-caution",
    dot: "bg-caution",
  },
  HIGH_RISK_IMPERSONATION: {
    label: "High-risk impersonation",
    short: "High risk",
    hex: "#e5484d",
    text: "text-highrisk",
    dot: "bg-highrisk",
  },
  INSUFFICIENT_EVIDENCE: {
    label: "Insufficient evidence",
    short: "Insufficient",
    hex: "#85858b",
    text: "text-fg2",
    dot: "bg-fg3",
  },
};

export const VERDICT_ORDER = [
  "HIGH_RISK_IMPERSONATION",
  "NEEDS_SECONDARY_VERIFICATION",
  "INSUFFICIENT_EVIDENCE",
  "TRUSTED",
];

const UNKNOWN = { label: "Not recorded", short: "Not recorded", hex: "#56565c", text: "text-fg3", dot: "bg-raised" };
export const verdictMeta = (verdict) => VERDICTS[verdict] || UNKNOWN;

export const SCENARIOS = {
  video_call: "Video call",
  voice_call: "Voice call",
  in_person: "In person",
};

export const MODALITIES = {
  voice_liveness: "Voice",
  face_liveness: "Face",
  face_id_match: "Face ↔ ID",
  doc_authenticity: "Document",
};

export const pct = (value, digits = 0) =>
  typeof value === "number" ? `${(value * 100).toFixed(digits)}%` : "—";

// Graded score bands used by every check card: genuine ≥ 0.65, suspicious ≥ 0.35.
export const scoreTone = (value) => {
  if (typeof value !== "number") return "text-fg3";
  if (value >= 0.65) return "text-trusted";
  if (value >= 0.35) return "text-caution";
  return "text-highrisk";
};

export const shortHash = (hash) => (hash ? `#${hash.slice(0, 8)}` : "—");

export const formatTime = (iso) =>
  iso ? new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }) : "—";

export const formatDateTime = (iso) =>
  iso
    ? new Date(iso).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
    : "—";

export const parseList = (raw) => {
  if (Array.isArray(raw)) return raw;
  try {
    const value = JSON.parse(raw || "[]");
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
};

// Labels come from the backend as SCREAMING_SNAKE; show them as a sentence.
export const humanize = (label) =>
  label ? label.charAt(0) + label.slice(1).toLowerCase().replace(/_/g, " ") : "";
