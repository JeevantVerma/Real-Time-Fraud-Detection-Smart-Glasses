import { MODULES, MODULE_STATUS } from '../lib/verdicts'

// One chip per module: checked or not, and its status.
export default function ModuleChips({ modules }) {
  return (
    <div className="grid grid-cols-2 gap-2">
      {MODULES.map(([key, label]) => {
        const m = modules?.[key]
        const st = m?.checked ? MODULE_STATUS[m.status] : null
        return (
          <div
            key={key}
            className={`rounded-2xl px-3 py-2.5 ring-1 ${st ? st.chip : 'bg-slate-50 text-slate-400 ring-slate-200'}`}
          >
            <div className="text-sm font-medium opacity-80">{label}</div>
            <div className="text-base font-bold">
              {st ? st.label : m?.checked ? m.status || 'Checked' : 'Not checked'}
              {m?.checked && m.source === 'glasses' && <span className="ml-1 text-xs font-semibold">(on glasses)</span>}
            </div>
          </div>
        )
      })}
    </div>
  )
}
