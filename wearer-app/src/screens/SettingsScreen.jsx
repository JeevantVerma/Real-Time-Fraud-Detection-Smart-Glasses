import { useState } from 'react'
import { getStatus, normaliseBase } from '../lib/api'
import { alertVerdict, permission, requestPermission } from '../lib/alerts'
import { DEFAULT_SETTINGS } from '../lib/storage'

function Toggle({ label, hint, checked, onChange }) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-4 py-3">
      <span>
        <span className="block text-lg font-semibold text-slate-900">{label}</span>
        {hint && <span className="block text-sm text-slate-500">{hint}</span>}
      </span>
      <input type="checkbox" className="peer sr-only" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span className="relative h-8 w-14 shrink-0 rounded-full bg-slate-300 transition after:absolute after:left-1 after:top-1 after:h-6 after:w-6 after:rounded-full after:bg-white after:shadow after:transition peer-checked:bg-emerald-500 peer-checked:after:translate-x-6 peer-focus-visible:ring-2 peer-focus-visible:ring-slate-900" />
    </label>
  )
}

const PERMISSION_TEXT = {
  granted: 'Allowed',
  denied: 'Blocked in the browser settings',
  default: 'Not asked yet',
  unsupported: 'Not supported in this browser',
}

export default function SettingsScreen({ settings, onChange }) {
  const [url, setUrl] = useState(settings.baseUrl)
  const [test, setTest] = useState(null) // {ok, text}
  const [perm, setPerm] = useState(permission())

  const saveUrl = (e) => {
    e.preventDefault()
    onChange({ baseUrl: normaliseBase(url) || DEFAULT_SETTINGS.baseUrl })
    setTest(null)
  }

  const testConnection = async () => {
    setTest({ ok: null, text: 'Testing…' })
    try {
      const s = await getStatus(normaliseBase(url))
      setTest({
        ok: true,
        text: `Gateway OK · server ${s.server_reachable ? 'reachable' : 'unreachable'} · glasses ${s.glasses_connected ? 'connected' : 'not connected'}`,
      })
    } catch (err) {
      setTest({ ok: false, text: err.message })
    }
  }

  const setNotifications = async (on) => {
    if (on && permission() !== 'granted') setPerm(await requestPermission())
    onChange({ notifications: on })
  }

  const sendTest = () =>
    alertVerdict(
      {
        id: `test_${Date.now()}`,
        verdict: 'HIGH_RISK_IMPERSONATION',
        recommended_action: 'Test alert: this is what a high-risk verdict looks and feels like.',
      },
      settings,
    )

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-extrabold text-slate-900">Settings</h1>

      <form onSubmit={saveUrl} className="space-y-3 rounded-3xl bg-white p-5 ring-1 ring-slate-200">
        <label className="block">
          <span className="text-lg font-semibold text-slate-900">Gateway address</span>
          <input
            type="url"
            inputMode="url"
            autoCapitalize="none"
            spellCheck="false"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-300 px-4 py-3 font-mono text-base focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/20"
          />
        </label>
        <div className="flex gap-2">
          <button type="submit" className="flex-1 rounded-xl bg-slate-900 py-3 text-base font-bold text-white">
            Save
          </button>
          <button type="button" onClick={testConnection} className="flex-1 rounded-xl bg-slate-100 py-3 text-base font-bold text-slate-900">
            Test
          </button>
        </div>
        {test && (
          <p className={`text-sm font-semibold ${test.ok === false ? 'text-red-700' : test.ok ? 'text-emerald-700' : 'text-slate-500'}`}>
            {test.text}
          </p>
        )}
        <p className="text-sm text-slate-500">Default: {DEFAULT_SETTINGS.baseUrl}</p>
      </form>

      <div className="divide-y divide-slate-100 rounded-3xl bg-white px-5 py-2 ring-1 ring-slate-200">
        <Toggle
          label="Notifications"
          hint={`Permission: ${PERMISSION_TEXT[perm] || perm}`}
          checked={settings.notifications}
          onChange={setNotifications}
        />
        <Toggle label="Vibration" hint="A different pattern for each verdict" checked={settings.vibration} onChange={(on) => onChange({ vibration: on })} />
        <div className="py-3">
          <button type="button" onClick={sendTest} className="w-full rounded-xl bg-slate-100 py-3 text-base font-bold text-slate-900">
            Send a test alert
          </button>
        </div>
      </div>

      <p className="px-1 text-sm text-slate-400">
        This app receives only scores and verdicts. It never receives or stores audio, images or ID photos.
      </p>
    </div>
  )
}
