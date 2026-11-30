// Small shared pieces so every card has the same padding, radius, type and states.

export const Card = ({ title, meta, aside, children, className = "" }) => (
  <section className={`rounded-2xl border bg-card p-5 ${className}`}>
    {(title || aside) && (
      <header className="mb-4 flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h2 className="text-[15px] font-medium leading-5 text-fg">{title}</h2>
          {meta && <p className="mt-1 text-[13px] leading-5 text-fg3">{meta}</p>}
        </div>
        {aside}
      </header>
    )}
    {children}
  </section>
);

const BUTTON = {
  primary: "bg-fg text-page hover:bg-white disabled:bg-raised disabled:text-fg3",
  secondary: "border bg-raised text-fg hover:bg-[#2a2a2d] disabled:text-fg3 disabled:hover:bg-raised",
  quiet: "text-fg2 hover:bg-raised hover:text-fg disabled:text-fg3",
};

export const Button = ({ variant = "secondary", className = "", children, ...props }) => (
  <button
    type="button"
    className={`inline-flex h-9 items-center gap-2 rounded-lg px-4 text-[13px] font-medium transition-[background-color,color,transform] duration-150 ease-out active:scale-[0.98] disabled:cursor-not-allowed disabled:active:scale-100 ${BUTTON[variant]} ${className}`}
    {...props}
  >
    {children}
  </button>
);

// A label on the left, a value on the right, values in one aligned column.
export const Row = ({ label, children, tone = "text-fg", mono = true }) => (
  <div className="flex items-baseline justify-between gap-4 py-2 text-[13px] leading-5">
    <span className="shrink-0 text-fg2">{label}</span>
    <span className={`min-w-0 text-right ${mono ? "font-mono tabular-nums" : ""} ${tone}`}>{children}</span>
  </div>
);

// The card's headline number: a score, with its status written next to it.
export const Score = ({ value, tone, status, placeholder }) => (
  <div className="flex items-baseline gap-3">
    <span className={`font-mono text-[28px] font-medium leading-none tabular-nums ${tone}`}>{value ?? "—"}</span>
    <span className="text-[13px] leading-5 text-fg2">{status || placeholder}</span>
  </div>
);

export const StatusDot = ({ className, label }) => (
  <span className="inline-flex items-center gap-2 text-[13px] leading-5 text-fg2">
    <span className={`h-2 w-2 shrink-0 rounded-full ${className}`} />
    {label}
  </span>
);

const NOTICE = {
  error: "border-highrisk/30 bg-highrisk/10 text-[#f2a3a5]",
  warn: "border-caution/30 bg-caution/10 text-[#efcd8f]",
  info: "bg-raised text-fg2",
};

export const Notice = ({ tone = "info", children, className = "" }) => (
  <p className={`rounded-lg border px-3 py-2 text-[13px] leading-5 ${NOTICE[tone]} ${className}`}>{children}</p>
);

// Raw measurements behind a score, quiet and in mono.
export const Details = ({ items }) => (
  <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 rounded-lg bg-sunk px-3 py-2 font-mono text-xs leading-5">
    {items.map(([label, value]) => (
      <div key={label} className="flex justify-between gap-2">
        <dt className="text-fg3">{label}</dt>
        <dd className="tabular-nums text-fg2">{value ?? "—"}</dd>
      </div>
    ))}
  </dl>
);
