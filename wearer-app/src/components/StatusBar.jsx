// Gateway / server / glasses health, plus the live stream state.
function Item({ label, ok }) {
  const dot = ok === true ? 'bg-emerald-400' : ok === false ? 'bg-red-500' : 'bg-slate-500'
  const word = ok === true ? 'OK' : ok === false ? 'down' : '—'
  return (
    <div className="flex items-center gap-1.5" aria-label={`${label}: ${word}`}>
      <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${dot}`} />
      <span className="text-slate-200">{label}</span>
    </div>
  )
}

export default function StatusBar({ gatewayOk, status, stream }) {
  // Without the gateway, nothing is known about the server or the glasses.
  const server = gatewayOk ? status?.server_reachable : null
  const glasses = gatewayOk ? status?.glasses_connected : null
  return (
    <div className="flex items-center justify-between gap-2 bg-slate-900 px-4 py-2 text-sm">
      <div className="flex items-center gap-3">
        <Item label="Gateway" ok={gatewayOk} />
        <Item label="Server" ok={server} />
        <Item label="Glasses" ok={glasses} />
      </div>
      {stream === 'live' ? (
        <span className="flex items-center gap-1.5 font-semibold text-emerald-300">
          <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
          Live
        </span>
      ) : (
        <span className="font-semibold text-amber-300">{stream === 'connecting' ? 'Connecting…' : 'Reconnecting…'}</span>
      )}
    </div>
  )
}
