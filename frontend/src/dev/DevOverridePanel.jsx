// DEV ONLY panel for overrides.js. Loaded lazily, and only when DEV_OVERRIDES is true,
// so it does not exist in a production build. Ctrl+Shift+A toggles it.
import { useEffect, useState, useSyncExternalStore } from "react";
import { MODALITIES, VERDICT_ORDER, formatDateTime, parseList, shortHash, verdictMeta } from "../lib/verdicts.js";
import {
  clearOverride,
  clearRecord,
  getOverrides,
  getRaw,
  getVersion,
  resetAll,
  setOverride,
  subscribe,
} from "./overrides.js";

const SHOWN = 20;

const useStore = () => {
  useSyncExternalStore(subscribe, getVersion);
  return { overrides: getOverrides(), raw: getRaw() };
};

const parseScores = (raw) => {
  try {
    return JSON.parse(raw || "{}") || {};
  } catch {
    return {};
  }
};

// Percent input bound to a 0-1 value; empty clears the override.
const PctInput = ({ value, original, onSet, onClear }) => (
  <span className="inline-flex items-center gap-1">
    <input
      type="number"
      min="0"
      max="100"
      step="1"
      value={typeof value === "number" ? Math.round(value * 100) : ""}
      placeholder={typeof original === "number" ? String(Math.round(original * 100)) : "—"}
      onChange={(e) => {
        if (e.target.value === "") return onClear();
        const n = Math.min(100, Math.max(0, Number(e.target.value)));
        if (!Number.isNaN(n)) onSet(n / 100);
      }}
      className="w-16 rounded border bg-page px-1.5 py-0.5 font-mono text-xs tabular-nums text-fg"
    />
    <span className="text-fg3">%</span>
  </span>
);

const ClearBtn = ({ onClick, show }) =>
  show ? (
    <button type="button" onClick={onClick} className="text-xs text-highrisk hover:underline">
      Clear
    </button>
  ) : (
    <span />
  );

const DevOverridePanel = () => {
  const [open, setOpen] = useState(false);
  const { overrides, raw } = useStore();
  const count = Object.keys(overrides).length;

  useEffect(() => {
    const onKey = (e) => {
      if (e.ctrlKey && e.shiftKey && (e.key === "A" || e.key === "a")) {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <>
      {count > 0 && (
        <div className="sticky top-0 z-50 flex flex-wrap items-center justify-center gap-3 bg-highrisk px-4 py-2 text-center text-sm font-medium text-white">
          DEV OVERRIDES ACTIVE: {count === 1 ? "1 record shows" : `${count} records show`} locally edited values, not
          server data.
          <button type="button" onClick={() => setOpen(true)} className="underline">
            Open panel
          </button>
          <button type="button" onClick={resetAll} className="underline">
            Reset all
          </button>
        </div>
      )}

      {open && (
        <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-[560px] flex-col border-l bg-card shadow-2xl">
          <div className="flex items-start justify-between gap-4 border-b px-5 py-4">
            <div>
              <h2 className="text-lg font-medium text-fg">Dev overrides</h2>
              <p className="mt-1 text-xs leading-5 text-fg3">
                Local to this browser, for testing UI states. Never sent to the server; the audit chain is unaffected.
                Ctrl+Shift+A closes.
              </p>
            </div>
            <button type="button" onClick={() => setOpen(false)} className="text-sm text-fg2 hover:text-fg">
              Close
            </button>
          </div>

          <div className="flex items-center justify-between border-b px-5 py-2 text-xs text-fg2">
            <span>
              {count} active · showing the newest {Math.min(SHOWN, raw.length)} records
            </span>
            <button
              type="button"
              onClick={resetAll}
              disabled={count === 0}
              className="rounded border px-2 py-1 text-fg disabled:opacity-40"
            >
              Reset all
            </button>
          </div>

          <div className="flex-1 overflow-y-auto px-5 py-3">
            {raw.length === 0 && <p className="text-sm text-fg3">Open the Security page to load records.</p>}
            {raw.slice(0, SHOWN).map((r) => {
              const o = overrides[r.id] || {};
              const scores = parseScores(r.modality_scores);
              const evaluated = parseList(r.evaluated_modalities);
              return (
                <div key={r.id} className={`mb-3 rounded-xl border px-3 py-3 ${overrides[r.id] ? "border-highrisk" : ""}`}>
                  <div className="mb-2 flex items-center justify-between text-xs text-fg3">
                    <span>
                      {formatDateTime(r.timestamp_utc)} · {shortHash(r.entry_hash)} · server: {verdictMeta(r.verdict).short}
                    </span>
                    <ClearBtn show={Boolean(overrides[r.id])} onClick={() => clearRecord(r.id)} />
                  </div>

                  <div className="grid grid-cols-[110px_1fr_auto] items-center gap-x-3 gap-y-2 text-sm">
                    <span className="text-fg2">Verdict</span>
                    <select
                      value={o.verdict || ""}
                      onChange={(e) =>
                        e.target.value ? setOverride(r.id, "verdict", e.target.value) : clearOverride(r.id, "verdict")
                      }
                      className="rounded border bg-page px-1.5 py-0.5 text-xs text-fg"
                    >
                      <option value="">(server value)</option>
                      {VERDICT_ORDER.map((k) => (
                        <option key={k} value={k}>
                          {verdictMeta(k).label}
                        </option>
                      ))}
                    </select>
                    <ClearBtn show={"verdict" in o} onClick={() => clearOverride(r.id, "verdict")} />

                    <span className="text-fg2">Risk</span>
                    <PctInput
                      value={o.fraud_risk_score}
                      original={r.fraud_risk_score}
                      onSet={(v) => setOverride(r.id, "fraud_risk_score", v)}
                      onClear={() => clearOverride(r.id, "fraud_risk_score")}
                    />
                    <ClearBtn show={"fraud_risk_score" in o} onClick={() => clearOverride(r.id, "fraud_risk_score")} />

                    {evaluated.map((m) => (
                      <FieldRow key={m} label={MODALITIES[m] || m}>
                        <PctInput
                          value={o.scores?.[m]}
                          original={scores[m]}
                          onSet={(v) => setOverride(r.id, ["scores", m], v)}
                          onClear={() => clearOverride(r.id, ["scores", m])}
                        />
                        <ClearBtn show={o.scores && m in o.scores} onClick={() => clearOverride(r.id, ["scores", m])} />
                      </FieldRow>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </>
  );
};

const FieldRow = ({ label, children }) => (
  <>
    <span className="text-fg2">{label}</span>
    {children}
  </>
);

export default DevOverridePanel;
