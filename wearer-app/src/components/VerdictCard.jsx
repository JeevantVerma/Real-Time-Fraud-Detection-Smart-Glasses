import { SCENARIOS, formatTime, timeAgo, verdictMeta } from '../lib/verdicts'
import { WifiOffIcon } from './Icons'

// The one big card the wearer reads in two seconds: verdict, what to do, when.
export default function VerdictCard({ event, now, onOpen }) {
  const meta = verdictMeta(event.verdict)
  return (
    <button
      type="button"
      onClick={onOpen}
      className={`block w-full rounded-3xl p-6 text-left shadow-lg transition-transform active:scale-[0.99] ${meta.card}`}
    >
      {/* {event.simulated && (
        <div className="mb-4 mr-2 inline-flex items-center rounded-full bg-fuchsia-700 px-3 py-1.5 text-sm font-black uppercase tracking-wide text-white">
          Simulated (dev): not a real check- I wanna test it!
        </div>
      )} */}
      {event.offline && (
        <div className="mb-4 inline-flex items-center gap-2 rounded-full bg-black/25 px-3 py-1.5 text-sm font-semibold">
          <WifiOffIcon className="h-4 w-4" />
          ⚠ Offline verdict from glasses
        </div>
      )}
      <div className="flex items-start gap-4">
        <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-black/15 text-3xl font-black">
          {meta.glyph}
        </span>
        <h2 className="text-[2rem] font-extrabold leading-tight tracking-tight">{meta.name}</h2>
      </div>
      <p className="mt-5 text-xl font-semibold leading-snug">{event.recommended_action}</p>
      <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-1 text-base font-medium opacity-90">
        <span>{SCENARIOS[event.scenario] || event.scenario}</span>
        <span aria-hidden>·</span>
        <span>{formatTime(event.timestamp)}</span>
        <span className="opacity-80">({timeAgo(event.timestamp, now)})</span>
      </div>
    </button>
  )
}
