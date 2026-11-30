import { VERDICT_ORDER, VERDICTS } from "../lib/verdicts.js";

const W = 720;
const H = 260;
const PAD = { top: 12, right: 8, bottom: 28, left: 32 };
const HOUR = 3600e3;
const DAY = 24 * HOUR;
// Stacked bottom to top: trusted first, high risk on top where the eye lands.
const STACK = [...VERDICT_ORDER].reverse();

const floorTo = (t, unit) => {
  const d = new Date(t);
  if (unit === HOUR) d.setMinutes(0, 0, 0);
  else d.setHours(0, 0, 0, 0);
  return d.getTime();
};

// Hourly buckets when the records span a day or less, daily buckets otherwise.
const bucketize = (records) => {
  const times = records.map((r) => new Date(r.timestamp_utc).getTime()).filter(Number.isFinite);
  if (!times.length) return { unit: HOUR, buckets: [] };
  const last = Math.max(...times);
  const first = Math.min(...times);
  const unit = last - first <= DAY ? HOUR : DAY;
  const minCount = unit === HOUR ? 12 : 7;
  const maxCount = unit === HOUR ? 24 : 30;
  const end = floorTo(last, unit);
  const span = Math.round((end - floorTo(first, unit)) / unit) + 1;
  const count = Math.min(maxCount, Math.max(minCount, span));
  const start = end - (count - 1) * unit;

  const buckets = Array.from({ length: count }, (_, i) => ({
    start: start + i * unit,
    counts: Object.fromEntries(VERDICT_ORDER.map((v) => [v, 0])),
    total: 0,
  }));
  records.forEach((r) => {
    const t = new Date(r.timestamp_utc).getTime();
    const i = Math.round((floorTo(t, unit) - start) / unit);
    if (i < 0 || i >= count || !(r.verdict in VERDICTS)) return;
    buckets[i].counts[r.verdict] += 1;
    buckets[i].total += 1;
  });
  return { unit, buckets };
};

const niceMax = (n) => {
  if (n <= 4) return 4;
  const step = 10 ** Math.floor(Math.log10(n));
  return Math.ceil(n / step) * step;
};

const label = (t, unit) =>
  unit === HOUR
    ? new Date(t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : new Date(t).toLocaleDateString([], { day: "numeric", month: "short" });

const VerdictChart = ({ records }) => {
  const { unit, buckets } = bucketize(records);
  const totals = Object.fromEntries(
    VERDICT_ORDER.map((v) => [v, records.filter((r) => r.verdict === v).length]),
  );
  if (!buckets.length) {
    return <p className="py-16 text-center text-[13px] text-fg3">No verdicts logged yet</p>;
  }

  const max = niceMax(Math.max(1, ...buckets.map((b) => b.total)));
  const innerW = W - PAD.left - PAD.right;
  const innerH = H - PAD.top - PAD.bottom;
  const slot = innerW / buckets.length;
  const barW = Math.min(28, slot * 0.6);
  const y = (v) => PAD.top + innerH - (v / max) * innerH;
  const ticks = [0, max / 2, max];
  const labelEvery = Math.ceil(buckets.length / 8);

  return (
    <div>
      <ul className="mb-4 flex flex-wrap gap-x-5 gap-y-1 text-[13px] leading-5">
        {VERDICT_ORDER.map((v) => (
          <li key={v} className="inline-flex items-center gap-2 text-fg2">
            <span className="h-2 w-2 rounded-full" style={{ backgroundColor: VERDICTS[v].hex }} />
            {VERDICTS[v].short}
            <span className="font-mono tabular-nums text-fg">{totals[v]}</span>
          </li>
        ))}
      </ul>

      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img" aria-label="Verdicts over time">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} stroke="rgba(237,237,237,0.08)" />
            <text x={PAD.left - 8} y={y(t) + 4} textAnchor="end" className="fill-fg3 font-mono text-[11px]">
              {Number.isInteger(t) ? t : t.toFixed(1)}
            </text>
          </g>
        ))}

        {buckets.map((b, i) => {
          const x = PAD.left + i * slot + (slot - barW) / 2;
          let acc = 0;
          const tip = `${label(b.start, unit)}: ${b.total} verdict${b.total === 1 ? "" : "s"}${
            b.total ? " (" + VERDICT_ORDER.filter((v) => b.counts[v]).map((v) => `${b.counts[v]} ${VERDICTS[v].short.toLowerCase()}`).join(", ") + ")" : ""
          }`;
          return (
            <g key={b.start}>
              <title>{tip}</title>
              <rect x={PAD.left + i * slot} y={PAD.top} width={slot} height={innerH} fill="transparent" />
              {STACK.map((v) => {
                const n = b.counts[v];
                if (!n) return null;
                const top = y(acc + n);
                const h = y(acc) - top;
                acc += n;
                return (
                  <rect key={v} x={x} y={top + 1} width={barW} height={Math.max(h - 1, 1)} rx={2} fill={VERDICTS[v].hex} />
                );
              })}
              {i % labelEvery === 0 && (
                <text x={x + barW / 2} y={H - 8} textAnchor="middle" className="fill-fg3 font-mono text-[11px]">
                  {label(b.start, unit)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
};

export default VerdictChart;
