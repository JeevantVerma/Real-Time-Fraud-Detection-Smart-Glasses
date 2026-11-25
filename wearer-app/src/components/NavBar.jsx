import { GearIcon, ListIcon, PlayIcon, ShieldIcon } from './Icons'

const TABS = [
  ['live', 'Live', ShieldIcon],
  ['session', 'Session', PlayIcon],
  ['history', 'History', ListIcon],
  ['settings', 'Settings', GearIcon],
]

export default function NavBar({ tab, onChange }) {
  return (
    <nav className="fixed inset-x-0 bottom-0 z-20 border-t border-slate-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur">
      <div className="mx-auto grid max-w-md grid-cols-4">
        {TABS.map(([key, label, Icon]) => {
          const active = tab === key
          return (
            <button
              key={key}
              type="button"
              onClick={() => onChange(key)}
              aria-current={active ? 'page' : undefined}
              className={`flex flex-col items-center gap-1 py-2.5 text-xs font-semibold ${active ? 'text-slate-900' : 'text-slate-400'}`}
            >
              <Icon className="h-6 w-6" />
              {label}
            </button>
          )
        })}
      </div>
    </nav>
  )
}
