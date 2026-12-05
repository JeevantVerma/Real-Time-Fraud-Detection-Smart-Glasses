import { useEffect, useRef, useState } from 'react'
import { getHistory, getStatus, streamUrl } from '../lib/api'

const RECONNECT_MS = 3000
const STATUS_POLL_MS = 5000

// Keeps one live connection to the gateway:
//  - the /app/stream WebSocket (verdicts + status pushes), reconnecting every few
//    seconds when it drops;
//  - a /app/status poll, so the status bar stays right even between pushes;
//  - the latest verdict, seeded from /app/history on start.
// `onVerdict` is called once per new verdict received live (not for history).
export function useGateway(baseUrl, onVerdict) {
  const [stream, setStream] = useState('connecting') // connecting | live | reconnecting
  const [status, setStatus] = useState(null)
  const [gatewayOk, setGatewayOk] = useState(null)
  const [latest, setLatest] = useState(null)
  const [liveEvents, setLiveEvents] = useState([])
  const onVerdictRef = useRef(onVerdict)
  const reconnectNowRef = useRef(null)

  useEffect(() => {
    onVerdictRef.current = onVerdict
  }, [onVerdict])

  // WebSocket with automatic reconnect.
  useEffect(() => {
    let ws
    let timer
    let closed = false
    const seen = new Set()

    const connect = () => {
      try {
        ws = new WebSocket(streamUrl(baseUrl))
      } catch {
        setStream('reconnecting')
        timer = setTimeout(connect, RECONNECT_MS)
        return
      }
      ws.onopen = () => {
        setStream('live')
        setGatewayOk(true)
      }
      ws.onmessage = (e) => {
        let msg
        try {
          msg = JSON.parse(e.data)
        } catch {
          return
        }
        if (msg.type === 'status' && msg.data) {
          setStatus(msg.data)
        } else if (msg.type === 'verdict' && msg.data?.id && !seen.has(msg.data.id)) {
          seen.add(msg.data.id)
          setLatest(msg.data)
          setLiveEvents((prev) => [msg.data, ...prev].slice(0, 50))
          onVerdictRef.current?.(msg.data)
        } else if (msg.type === 'dev_cleared') {
          // DEV ONLY (gateway DEV_FEAT=1): the dev page removed the verdicts it made.
          const gone = new Set(msg.data?.ids || [])
          setLiveEvents((prev) => {
            const kept = prev.filter((v) => !gone.has(v.id))
            setLatest((cur) => (cur && gone.has(cur.id) ? kept[0] || null : cur))
            return kept
          })
        }
      }
      ws.onclose = () => {
        if (closed) return
        setStream('reconnecting')
        timer = setTimeout(connect, RECONNECT_MS)
      }
      ws.onerror = () => ws.close()
    }

    // Used when the app comes back to the screen: reconnect now instead of waiting for the timer,
    // and replace a socket that Android may have silently left half-dead.
    reconnectNowRef.current = () => {
      if (closed) return
      clearTimeout(timer)
      if (ws) {
        ws.onclose = null
        ws.close()
      }
      connect()
    }

    setStream('connecting')
    connect()
    return () => {
      reconnectNowRef.current = null
      closed = true
      clearTimeout(timer)
      if (ws) {
        ws.onclose = null
        ws.close()
      }
    }
  }, [baseUrl])

  // Status poll.
  useEffect(() => {
    let cancelled = false
    const poll = async () => {
      try {
        const s = await getStatus(baseUrl)
        if (!cancelled) {
          setStatus(s)
          setGatewayOk(s.gateway === 'ok')
        }
      } catch {
        if (!cancelled) setGatewayOk(false)
      }
    }
    poll()
    const id = setInterval(poll, STATUS_POLL_MS)
    return () => {
      cancelled = true
      clearInterval(id)
    }
  }, [baseUrl])

  // Seed the main screen with the newest verdict the gateway already has.
  useEffect(() => {
    let cancelled = false
    getHistory(baseUrl, 1)
      .then((v) => {
        if (!cancelled && v[0]) setLatest((cur) => cur || v[0])
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [baseUrl])

  // Coming back to the app (switching tabs/apps, unlocking the phone): Android pauses the page's
  // WebSocket while it is in the background, so verdicts sent meanwhile never arrive. Fetch what the
  // gateway has and merge it in, without notifying again for verdicts that happened while away.
  useEffect(() => {
    let cancelled = false
    const catchUp = async () => {
      try {
        const missed = await getHistory(baseUrl, 50)
        if (cancelled || !missed.length) return
        setLiveEvents((prev) => {
          const byId = new Map(prev.map((v) => [v.id, v]))
          for (const v of missed) if (!byId.has(v.id)) byId.set(v.id, v)
          return [...byId.values()]
            .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
            .slice(0, 50)
        })
        setLatest((cur) => (!cur || new Date(missed[0].timestamp) > new Date(cur.timestamp) ? missed[0] : cur))
      } catch {
        /* the status poll already shows when the gateway is unreachable */
      }
    }
    const onReturn = () => {
      if (document.visibilityState === 'visible') {
        reconnectNowRef.current?.()
        catchUp()
      }
    }
    document.addEventListener('visibilitychange', onReturn)
    window.addEventListener('focus', onReturn)
    window.addEventListener('pageshow', onReturn)
    return () => {
      cancelled = true
      document.removeEventListener('visibilitychange', onReturn)
      window.removeEventListener('focus', onReturn)
      window.removeEventListener('pageshow', onReturn)
    }
  }, [baseUrl])

  return { stream, status, gatewayOk, latest, liveEvents }
}

// Re-render every `ms` so "12 s ago" labels stay current.
export function useNow(ms = 1000) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), ms)
    return () => clearInterval(id)
  }, [ms])
  return now
}
