import { useEffect, useMemo, useState } from 'react'
import { getHistory } from '../lib/api'
import { SCENARIOS, VERDICTS, formatDateTime, verdictMeta } from '../lib/verdicts'

const FILTERS = [['ALL', 'All'], ...Object.entries(VERDICTS).map(([k, v]) => [k, v.name])]

// Past verdicts, newest first: what the gateway has, plus anything received live since.
export default function HistoryScreen({ baseUrl, liveEvents, onOpen }) {
  const [fetched, setFetched] = useState([])
  const [state, setState] = useState('loading') // loading | ok | error
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('ALL')

  const load = async () => {
    setState('loading')
    try {
      setFetched(await getHistory(baseUrl, 50))
      setState('ok')
    } catch (err) {
      setError(err.message)
      setState('error')
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [baseUrl])

  const items = useMemo(() => {
    const byId = new Map()
    for (const v of [...liveEvents, ...fetched]) if (!byId.has(v.id)) byId.set(v.id, v)
    return [...byId.values()]
      .sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
      .filter((v) => filter === 'ALL' || v.verdict === filter)
  }, [liveEvents, fetched, filter])

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-extrabold text-slate-900">History</h1>
        <button type="button" onClick={load} className="rounded-xl px-3 py-2 text-base font-semibold text-blue-700">
          Refresh
        </button>
      </div>

      <div className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4 pb-1">
        {FILTERS.map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setFilter(key)}
            className={`shrink-0 rounded-full px-4 py-2 text-sm font-semibold ring-1 ${
              filter === key ? 'bg-slate-900 text-white ring-slate-900' : 'bg-white text-slate-600 ring-slate-200'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {state === 'error' && items.length === 0 && (
        <p className="rounded-2xl bg-red-50 p-4 text-base font-semibold text-red-700 ring-1 ring-red-200">{error}</p>
      )}
      {state === 'loading' && items.length === 0 && <p className="py-8 text-center text-slate-400">Loading…</p>}
      {state !== 'loading' && items.length === 0 && state !== 'error' && (
        <p className="py-8 text-center text-lg text-slate-400">No verdicts yet.</p>
      )}

      <ul className="space-y-2">
        {items.map((v) => {
          const meta = verdictMeta(v.verdict)
          return (
            <li key={v.id}>
              <button
                type="button"
                onClick={() => onOpen(v)}
                className="flex w-full items-stretch overflow-hidden rounded-2xl bg-white text-left ring-1 ring-slate-200 active:bg-slate-50"
              >
                <span className={`w-2.5 shrink-0 ${meta.dot}`} />
                <span className="flex-1 px-4 py-3">
                  <span className="block text-lg font-bold text-slate-900">{meta.name}</span>
                  <span className="block text-sm text-slate-500">
                    {SCENARIOS[v.scenario] || v.scenario} · {formatDateTime(v.timestamp)}
                  </span>
                  {(v.simulated || v.offline || v.threat_intel?.matched) && (
                    <span className="mt-1.5 flex flex-wrap gap-1.5">
                      {/* {v.simulated && (
                        <span className="rounded-full bg-fuchsia-100 px-2 py-0.5 text-xs font-bold text-fuchsia-800">Simulated (dev)</span>
                      )} */}
                      {v.offline && (
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-bold text-slate-700">Offline</span>
                      )}
                      {v.threat_intel?.matched && (
                        <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs font-bold text-red-700">Known-bad indicator</span>
                      )}
                    </span>
                  )}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
