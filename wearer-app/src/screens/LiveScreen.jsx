import VerdictCard from '../components/VerdictCard'
import ModuleChips from '../components/ModuleChips'
import ThreatBanner from '../components/ThreatBanner'
import { BellIcon } from '../components/Icons'
import { SCENARIOS, formatTime } from '../lib/verdicts'

// Main screen: the latest verdict, big.
export default function LiveScreen({ latest, session, now, showAlertsPrompt, onEnableAlerts, onDismissAlerts, onNewSession, onOpen }) {
  return (
    <div className="space-y-4">
      {showAlertsPrompt && (
        <div className="flex items-start gap-3 rounded-2xl bg-blue-50 p-4 ring-1 ring-blue-200">
          <BellIcon className="mt-0.5 h-6 w-6 shrink-0 text-blue-700" />
          <div className="flex-1">
            <p className="text-base font-bold text-blue-900">Turn on alerts</p>
            <p className="text-sm text-blue-800">Get a notification and vibration for every new verdict.</p>
            <div className="mt-3 flex gap-2">
              <button type="button" onClick={onEnableAlerts} className="rounded-xl bg-blue-600 px-4 py-2 text-base font-bold text-white">
                Allow
              </button>
              <button type="button" onClick={onDismissAlerts} className="rounded-xl px-4 py-2 text-base font-semibold text-blue-800">
                Not now
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="flex items-center justify-between gap-3 rounded-2xl bg-white px-4 py-3 ring-1 ring-slate-200">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Session</p>
          <p className="truncate text-lg font-bold text-slate-900">
            {session ? `${SCENARIOS[session.scenario] || session.scenario} · since ${formatTime(session.started_at)}` : 'Not started'}
          </p>
        </div>
        <button type="button" onClick={onNewSession} className="shrink-0 rounded-xl bg-slate-900 px-4 py-2.5 text-base font-bold text-white">
          {session ? 'Change' : 'Start'}
        </button>
      </div>

      {latest ? (
        <>
          <ThreatBanner threat={latest.threat_intel} />
          <VerdictCard event={latest} now={now} onOpen={() => onOpen(latest)} />
          <ModuleChips modules={latest.modules} />
          <p className="text-center text-sm text-slate-400">Tap the card for scores and details.</p>
        </>
      ) : (
        <div className="rounded-3xl border-2 border-dashed border-slate-300 p-10 text-center">
          <p className="text-2xl font-bold text-slate-500">Waiting for a verdict…</p>
          <p className="mt-2 text-base text-slate-400">It appears here as soon as the glasses send one.</p>
        </div>
      )}
    </div>
  )
}
