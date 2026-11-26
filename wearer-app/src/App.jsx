import { useCallback, useEffect, useRef, useState } from 'react'
import StatusBar from './components/StatusBar'
import NavBar from './components/NavBar'
import LiveScreen from './screens/LiveScreen'
import SessionScreen from './screens/SessionScreen'
import HistoryScreen from './screens/HistoryScreen'
import SettingsScreen from './screens/SettingsScreen'
import VerdictDetail from './screens/VerdictDetail'
import { useGateway, useNow } from './hooks/useGateway'
import { alertVerdict, notificationsSupported, permission, requestPermission } from './lib/alerts'
import { DEFAULT_SETTINGS, load, save } from './lib/storage'

const SETTINGS_KEY = 'wearer.settings'
const SESSION_KEY = 'wearer.session'

export default function App() {
  const [settings, setSettings] = useState(() => load(SETTINGS_KEY, DEFAULT_SETTINGS))
  const [session, setSession] = useState(() => {
    const s = load(SESSION_KEY, {})
    return s.session_id ? s : null
  })
  const [tab, setTab] = useState(() => (session ? 'live' : 'session'))
  const [detail, setDetail] = useState(null)
  const [perm, setPerm] = useState(permission())
  const now = useNow(1000)

  // Alerts read the latest settings without forcing the stream to reconnect.
  const settingsRef = useRef(settings)
  useEffect(() => {
    settingsRef.current = settings
  }, [settings])
  const onVerdict = useCallback((event) => alertVerdict(event, settingsRef.current), [])

  // Each tab starts at the top (otherwise the Session screen's scroll carries over).
  useEffect(() => {
    window.scrollTo(0, 0)
  }, [tab])

  const { stream, status, gatewayOk, latest, liveEvents } = useGateway(settings.baseUrl, onVerdict)

  const updateSettings = (patch) =>
    setSettings((cur) => {
      const next = { ...cur, ...patch }
      save(SETTINGS_KEY, next)
      return next
    })

  const onSessionStarted = (s) => {
    setSession(s)
    save(SESSION_KEY, s)
    setTab('live')
  }

  // First launch: ask for notification permission from a tap (browsers ignore
  // or hide prompts that don't come from a user gesture). The tap also unlocks
  // vibration on Android.
  const enableAlerts = async () => {
    const p = await requestPermission()
    setPerm(p)
    updateSettings({ alertsPrompted: true, notifications: p === 'granted' ? true : settings.notifications })
    try {
      navigator.vibrate?.(60)
    } catch {
      /* ignore */
    }
  }

  const showAlertsPrompt =
    notificationsSupported() && perm === 'default' && settings.notifications && !settings.alertsPrompted

  return (
    <div className="min-h-dvh bg-slate-100 text-slate-900">
      <header className="sticky top-0 z-10 pt-[env(safe-area-inset-top)] shadow-sm">
        <div className="flex items-center justify-between bg-slate-950 px-4 py-2.5">
          <span className="text-lg font-extrabold tracking-tight text-white">Glasses Verdicts</span>
        </div>
        <StatusBar gatewayOk={gatewayOk} status={status} stream={stream} />
      </header>

      <main className="mx-auto max-w-md px-4 pb-28 pt-4">
        {tab === 'live' && (
          <LiveScreen
            latest={latest}
            session={session}
            now={now}
            showAlertsPrompt={showAlertsPrompt}
            onEnableAlerts={enableAlerts}
            onDismissAlerts={() => updateSettings({ alertsPrompted: true })}
            onNewSession={() => setTab('session')}
            onOpen={setDetail}
          />
        )}
        {tab === 'session' && <SessionScreen baseUrl={settings.baseUrl} session={session} onStarted={onSessionStarted} />}
        {tab === 'history' && <HistoryScreen baseUrl={settings.baseUrl} liveEvents={liveEvents} onOpen={setDetail} />}
        {tab === 'settings' && <SettingsScreen settings={settings} onChange={updateSettings} />}
      </main>

      <NavBar tab={tab} onChange={setTab} />
      {detail && <VerdictDetail event={detail} onClose={() => setDetail(null)} />}
    </div>
  )
}
