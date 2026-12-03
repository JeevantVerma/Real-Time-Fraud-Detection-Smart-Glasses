import { useEffect } from 'react'
import ThreatBanner from '../components/ThreatBanner'
import { CloseIcon } from '../components/Icons'
import { MODULES, MODULE_STATUS, SCENARIOS, formatDateTime, verdictMeta } from '../lib/verdicts'

// Full-screen sheet with everything about one verdict, including per-module scores.
export default function VerdictDetail({ event, onClose }) {
  const meta = verdictMeta(event.verdict)

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="fixed inset-0 z-30 overflow-y-auto bg-slate-100" role="dialog" aria-modal="true" aria-label={meta.name}>
      <div className={`${meta.card} px-5 pb-6 pt-[calc(env(safe-area-inset-top)+1rem)]`}>
        <div className="mx-auto max-w-md">
          <div className="flex items-start justify-between gap-3">
            <h2 className="text-3xl font-extrabold leading-tight">{meta.name}</h2>
            <button type="button" onClick={onClose} aria-label="Close" className="rounded-full bg-black/15 p-2">
              <CloseIcon className="h-6 w-6" />
            </button>
          </div>
          <p className="mt-3 text-xl font-semibold">{event.recommended_action}</p>
          <p className="mt-3 text-base opacity-90">
            {SCENARIOS[event.scenario] || event.scenario} · {formatDateTime(event.timestamp)}
          </p>
          {event.simulated && (
            <p className="mt-3 mr-2 inline-block rounded-full bg-fuchsia-700 px-3 py-1.5 text-sm font-black uppercase tracking-wide text-white">Simulated (dev): not a real check</p>
          )}
          {event.offline && (
            <p className="mt-3 inline-block rounded-full bg-black/25 px-3 py-1 text-sm font-semibold">⚠ Offline verdict from glasses</p>
          )}
        </div>
      </div>

      <div className="mx-auto max-w-md space-y-4 p-4 pb-10">
        <ThreatBanner threat={event.threat_intel} />

        <section className="rounded-3xl bg-white p-5 ring-1 ring-slate-200">
          <div className="flex items-baseline justify-between">
            <h3 className="text-lg font-bold text-slate-900">Overall risk</h3>
            <span className="text-2xl font-extrabold text-slate-900">
              {typeof event.risk_score === 'number' ? `${Math.round(event.risk_score * 100)}%` : '—'}
            </span>
          </div>
          {typeof event.risk_score === 'number' && (
            <div className="mt-2 h-3 overflow-hidden rounded-full bg-slate-100">
              <div className={`h-full ${meta.bar}`} style={{ width: `${Math.round(event.risk_score * 100)}%` }} />
            </div>
          )}
        </section>

        <section className="space-y-4 rounded-3xl bg-white p-5 ring-1 ring-slate-200">
          <h3 className="text-lg font-bold text-slate-900">Checks</h3>
          <p className="-mt-2 text-sm text-slate-500">Score: higher means more likely genuine.</p>
          {MODULES.map(([key, label]) => {
            const m = event.modules?.[key]
            const st = m?.checked ? MODULE_STATUS[m.status] : null
            return (
              <div key={key}>
                <div className="flex items-baseline justify-between gap-2">
                  <span className="text-base font-semibold text-slate-900">{label}</span>
                  <span className={`text-sm font-bold ${m?.checked ? 'text-slate-700' : 'text-slate-400'}`}>
                    {m?.checked
                      ? `${st?.label || m.status || 'Checked'}${typeof m.score === 'number' ? ` · ${m.score.toFixed(2)}` : ''}${m.source ? ` · ${m.source}` : ''}`
                      : 'Not checked'}
                  </span>
                </div>
                <div className="mt-1.5 h-2.5 overflow-hidden rounded-full bg-slate-100">
                  {m?.checked && typeof m.score === 'number' && (
                    <div className={`h-full ${st?.bar || 'bg-slate-400'}`} style={{ width: `${Math.round(m.score * 100)}%` }} />
                  )}
                </div>
              </div>
            )
          })}
        </section>

        <p className="px-1 font-mono text-xs text-slate-400">
          {event.id} · session {event.session_id}
        </p>
      </div>
    </div>
  )
}
