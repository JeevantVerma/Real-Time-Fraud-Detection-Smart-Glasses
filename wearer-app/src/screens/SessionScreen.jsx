import { useState } from 'react'
import { startSession } from '../lib/api'
import { IdIcon, PhoneIcon, VideoIcon } from '../components/Icons'

const OPTIONS = [
  ['video_call', 'Video call', 'Voice + face', VideoIcon],
  ['voice_call', 'Voice call', 'Voice only', PhoneIcon],
  ['in_person', 'In person', 'ID document + face', IdIcon],
]

// Tell the gateway which kind of interaction is happening, so fusion knows
// which checks are required. Caller number / link are optional and are only
// used for the known-bad indicator lookup.
export default function SessionScreen({ baseUrl, session, onStarted }) {
  const [scenario, setScenario] = useState(session?.scenario || null)
  const [callerNumber, setCallerNumber] = useState('')
  const [callerLink, setCallerLink] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const start = async (e) => {
    e.preventDefault()
    if (!scenario) return
    setBusy(true)
    setError('')
    try {
      const res = await startSession(baseUrl, { scenario, callerNumber, callerLink })
      setCallerNumber('')
      setCallerLink('')
      onStarted(res)
    } catch (err) {
      setError(err.message || 'Could not start the session')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={start} className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">What's happening?</h1>
        <p className="mt-1 text-base text-slate-500">Pick the interaction, then tap Start.</p>
      </div>

      <div className="grid gap-3" role="radiogroup" aria-label="Scenario">
        {OPTIONS.map(([key, label, hint, Icon]) => {
          const active = scenario === key
          return (
            <button
              key={key}
              type="button"
              role="radio"
              aria-checked={active}
              onClick={() => setScenario(key)}
              className={`flex items-center gap-4 rounded-3xl border-2 p-5 text-left transition ${
                active ? 'border-slate-900 bg-slate-900 text-white shadow-lg' : 'border-slate-200 bg-white text-slate-900'
              }`}
            >
              <Icon className="h-10 w-10 shrink-0" />
              <span>
                <span className="block text-2xl font-bold">{label}</span>
                <span className={`block text-base ${active ? 'text-slate-300' : 'text-slate-500'}`}>{hint}</span>
              </span>
            </button>
          )
        })}
      </div>

      <div className="space-y-4 rounded-3xl bg-white p-5 ring-1 ring-slate-200">
        <p className="text-sm font-semibold uppercase tracking-wide text-slate-500">Optional</p>
        <label className="block">
          <span className="text-base font-semibold text-slate-700">Caller's phone number</span>
          <input
            type="tel"
            inputMode="tel"
            autoComplete="off"
            value={callerNumber}
            onChange={(e) => setCallerNumber(e.target.value)}
            placeholder="+91 …"
            className="mt-1 w-full rounded-xl border border-slate-300 px-4 py-3 text-lg focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/20"
          />
        </label>
        <label className="block">
          <span className="text-base font-semibold text-slate-700">Link or email domain</span>
          <input
            type="text"
            inputMode="url"
            autoCapitalize="none"
            autoComplete="off"
            spellCheck="false"
            value={callerLink}
            onChange={(e) => setCallerLink(e.target.value)}
            placeholder="e.g. gov-portal.example"
            className="mt-1 w-full rounded-xl border border-slate-300 px-4 py-3 text-lg focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/20"
          />
        </label>
      </div>

      {error && (
        <p className="rounded-2xl bg-red-50 p-4 text-base font-semibold text-red-700 ring-1 ring-red-200" role="alert">
          {error}. Check the gateway address in Settings.
        </p>
      )}

      <button
        type="submit"
        disabled={!scenario || busy}
        className="w-full rounded-3xl bg-blue-600 py-5 text-2xl font-extrabold text-white shadow-lg transition active:scale-[0.99] disabled:bg-slate-300 disabled:shadow-none"
      >
        {busy ? 'Starting…' : 'Start'}
      </button>
    </form>
  )
}
