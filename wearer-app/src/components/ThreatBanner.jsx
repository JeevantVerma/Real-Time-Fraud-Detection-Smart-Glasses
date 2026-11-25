import { AlertIcon } from './Icons'

const TYPE = { phone: 'Phone number', domain: 'Link / domain', document_hash: 'Document' }

// Shown when the caller's number, link or document matches a known-bad indicator.
export default function ThreatBanner({ threat }) {
  if (!threat?.matched) return null
  return (
    <div className="rounded-2xl bg-red-700 p-4 text-white shadow" role="alert">
      <div className="flex items-center gap-2 text-lg font-extrabold">
        <AlertIcon className="h-6 w-6 shrink-0" />
        Known-bad indicator
      </div>
      <ul className="mt-2 space-y-1 text-base">
        {(threat.matches || []).map((m, i) => (
          <li key={i}>
            <span className="font-semibold">{TYPE[m.type] || m.type}</span>
            <span className="ml-2 rounded bg-white/20 px-1.5 py-0.5 text-xs font-bold uppercase">{m.severity}</span>
            {m.note && <div className="text-sm opacity-90">{m.note}</div>}
          </li>
        ))}
      </ul>
    </div>
  )
}
