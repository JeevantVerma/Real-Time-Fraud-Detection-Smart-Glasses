// Display rules for verdicts, modules and scenarios (wearer-app brief, section 3).
// Class names are written out in full so Tailwind keeps them in the build.

export const VERDICTS = {
  TRUSTED: {
    name: 'Trusted',
    glyph: '✓',
    card: 'bg-emerald-600 text-white',
    dot: 'bg-emerald-500',
    soft: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
    bar: 'bg-emerald-500',
    vibrate: [100],
  },
  NEEDS_SECONDARY_VERIFICATION: {
    name: 'Needs secondary verification',
    glyph: '!',
    card: 'bg-amber-400 text-slate-950',
    dot: 'bg-amber-400',
    soft: 'bg-amber-50 text-amber-900 ring-amber-200',
    bar: 'bg-amber-400',
    vibrate: [200, 100, 200],
  },
  HIGH_RISK_IMPERSONATION: {
    name: 'High-risk impersonation',
    glyph: '✕',
    card: 'bg-red-600 text-white',
    dot: 'bg-red-600',
    soft: 'bg-red-50 text-red-800 ring-red-200',
    bar: 'bg-red-600',
    vibrate: [300, 100, 300, 100, 300],
  },
  INSUFFICIENT_EVIDENCE: {
    name: 'Insufficient evidence',
    glyph: '?',
    card: 'bg-slate-500 text-white',
    dot: 'bg-slate-400',
    soft: 'bg-slate-100 text-slate-700 ring-slate-200',
    bar: 'bg-slate-400',
    vibrate: [100, 100, 100],
  },
}

export const verdictMeta = (v) => VERDICTS[v] || VERDICTS.INSUFFICIENT_EVIDENCE

export const SCENARIOS = {
  video_call: 'Video call',
  voice_call: 'Voice call',
  in_person: 'In person',
}

export const MODULES = [
  ['voice', 'Voice'],
  ['face', 'Face'],
  ['document', 'ID document'],
  ['face_id', 'Face ↔ ID'],
]

export const MODULE_STATUS = {
  genuine: { label: 'Genuine', chip: 'bg-emerald-100 text-emerald-800 ring-emerald-300', bar: 'bg-emerald-500' },
  suspicious: { label: 'Suspicious', chip: 'bg-amber-100 text-amber-900 ring-amber-300', bar: 'bg-amber-400' },
  fake: { label: 'Fake', chip: 'bg-red-100 text-red-800 ring-red-300', bar: 'bg-red-600' },
}

export function formatTime(iso) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

export function formatDateTime(iso) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

export function timeAgo(iso, now = Date.now()) {
  const s = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000))
  if (Number.isNaN(s)) return ''
  if (s < 5) return 'just now'
  if (s < 60) return `${s} s ago`
  const m = Math.round(s / 60)
  if (m < 60) return `${m} min ago`
  return `${Math.round(m / 60)} h ago`
}
