import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { Button, Card, Notice } from "./ui.jsx";
import VerdictChart from "./VerdictChart.jsx";
import { fetchInjected, mergeInjected } from "../dev/injected.js";
import { useDevOverrides } from "../dev/overrides.js";
import { describeError, fetchChainHead, fetchSessions, verifyChain } from "../services/api.js";
import {
  MODALITIES,
  SCENARIOS,
  formatDateTime,
  formatTime,
  parseList,
  pct,
  scoreTone,
  shortHash,
  verdictMeta,
} from "../lib/verdicts.js";

const LIMIT = 100;
const REFRESH_MS = 15000;

const parseScores = (raw) => {
  try {
    return JSON.parse(raw || "{}") || {};
  } catch {
    return {};
  }
};

// The record's own hash, the signature of every logged verdict.
const HashStamp = ({ hash }) => (
  <span className="font-mono text-xs tabular-nums text-fg3" title={hash || "Logged before the audit chain existed"}>
    {shortHash(hash)}
  </span>
);

const VerdictTag = ({ verdict }) => {
  const meta = verdictMeta(verdict);
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap text-[13px] leading-5 text-fg">
      <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: meta.hex }} />
      {meta.short}
    </span>
  );
};

const Checks = ({ record }) => {
  const scores = parseScores(record.modality_scores);
  const evaluated = parseList(record.evaluated_modalities);
  if (!evaluated.length) return <span className="text-fg3">None</span>;
  return (
    <span className="flex flex-wrap gap-x-3 gap-y-0.5">
      {evaluated.map((m) => (
        <span key={m} className="whitespace-nowrap">
          <span className="text-fg3">{MODALITIES[m] || m} </span>
          <span className={`font-mono tabular-nums ${scoreTone(scores[m])}`}>{pct(scores[m])}</span>
        </span>
      ))}
    </span>
  );
};

const Stat = ({ label, value, note, tone = "text-fg" }) => (
  <div className="rounded-2xl border bg-card px-5 py-4">
    <p className="text-[13px] leading-5 text-fg2">{label}</p>
    <p className={`mt-2 font-mono text-[28px] font-medium leading-8 tabular-nums ${tone}`}>{value}</p>
    <p className="mt-1 text-[13px] leading-5 text-fg3">{note}</p>
  </div>
);

const SecurityView = () => {
  const [serverRecords, setRecords] = useState([]);
  // Identity unless the dev-only override flag is on (see src/dev/overrides.js).
  const records = useDevOverrides(serverRecords);
  const [chain, setChain] = useState(null);
  const [chainHead, setChainHead] = useState(null);
  const [state, setState] = useState("loading"); // loading | ok | error
  const [error, setError] = useState("");
  const [updated, setUpdated] = useState(null);
  const [showAll, setShowAll] = useState(false);

  const load = useCallback(async () => {
    try {
      const [sessions, verify, headInfo, injected] = await Promise.all([
        fetchSessions(LIMIT),
        verifyChain(),
        fetchChainHead(),
        fetchInjected(), // dev only: [] unless VITE_DEV_OVERRIDES=1 (see src/dev/injected.js)
      ]);
      setRecords(mergeInjected(sessions, injected));
      setChain(verify);
      setChainHead(headInfo);
      setUpdated(new Date());
      setError("");
      setState("ok");
    } catch (err) {
      setError(describeError(err));
      setState((s) => (s === "ok" ? "ok" : "error"));
    }
  }, []);

  useEffect(() => {
    const first = setTimeout(load, 0);
    const timer = setInterval(load, REFRESH_MS);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [load]);

  const highRisk = useMemo(() => records.filter((r) => r.verdict === "HIGH_RISK_IMPERSONATION"), [records]);

  const threatRows = useMemo(() => {
    const byId = new Map();
    records.forEach((r) => {
      parseList(r.threat_matches).forEach((id) => {
        const row = byId.get(id) || { id, count: 0, last: r.timestamp_utc, lastVerdict: r.verdict };
        row.count += 1;
        byId.set(id, row); // records arrive newest first, so the first one seen is the latest
      });
    });
    return [...byId.values()].sort((a, b) => b.count - a.count);
  }, [records]);
  const withThreat = useMemo(() => records.filter((r) => parseList(r.threat_matches).length > 0).length, [records]);

  const oldest = records.length ? records[records.length - 1].timestamp_utc : null;
  const visible = showAll ? records : records.slice(0, 20);

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[28px] font-medium leading-9">Security</h1>
          <p className="mt-1 text-[15px] leading-[22px] text-fg2">
            {records.length
              ? `The last ${records.length} verdicts logged by the analysis server, since ${formatDateTime(oldest)}`
              : "Verdicts logged by the analysis server"}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {updated && <span className="font-mono text-xs text-fg3">Updated {formatTime(updated.toISOString())}</span>}
          <Button onClick={load}>
            <RefreshCw size={16} strokeWidth={1.5} />
            Refresh
          </Button>
        </div>
      </div>

      {error && (
        <Notice tone="error" className="mb-6">
          {error}
          {state === "ok" ? ". Showing the last data that loaded" : ""}
        </Notice>
      )}

      {state === "loading" && <p className="py-16 text-center text-[15px] text-fg3">Loading verdicts</p>}

      {state === "ok" && (
        <div className="enter flex flex-col gap-6">
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="Verdicts logged" value={records.length} note={oldest ? `Since ${formatDateTime(oldest)}` : "None yet"} />
            <Stat
              label="High-risk impersonation"
              value={highRisk.length}
              tone={highRisk.length ? "text-highrisk" : "text-fg"}
              note={records.length ? `${pct(highRisk.length / records.length)} of logged verdicts` : "—"}
            />
            <Stat
              label="Threat-intel matches"
              value={withThreat}
              tone={withThreat ? "text-highrisk" : "text-fg"}
              note={`${threatRows.length} known-bad ${threatRows.length === 1 ? "indicator" : "indicators"} seen`}
            />
            <Stat
              label="Audit chain"
              value={chain?.ok ? "Intact" : `Record ${chain?.first_bad_id}`}
              tone={chain?.ok ? "text-trusted" : "text-highrisk"}
              note={chain?.ok ? `${chain.checked} records verified` : "Altered after it was logged"}
            />
          </section>

          <section className="grid gap-6 xl:grid-cols-3">
            <Card title="Verdicts over time" meta="Each bar counts the verdicts logged in that period" className="xl:col-span-2">
              <VerdictChart records={records} />
            </Card>

            <Card title="Audit chain" meta="Every record is hashed with the one before it, so an edit breaks the chain">
              <div
                className={`flex items-center gap-3 rounded-xl border px-4 py-3 ${
                  chain?.ok ? "border-trusted/25 bg-trusted/10" : "border-highrisk/30 bg-highrisk/10"
                }`}
              >
                {chain?.ok ? (
                  <ShieldCheck size={18} strokeWidth={1.5} className="shrink-0 text-trusted" />
                ) : (
                  <ShieldAlert size={18} strokeWidth={1.5} className="shrink-0 text-highrisk" />
                )}
                <div>
                  <p className={`text-[15px] font-medium leading-[22px] ${chain?.ok ? "text-trusted" : "text-highrisk"}`}>
                    {chain?.ok ? "Chain intact" : `Record ${chain?.first_bad_id} altered`}
                  </p>
                  <p className="text-[13px] leading-5 text-fg2">
                    {chain?.ok
                      ? `${chain.checked} records recomputed, all match`
                      : `Records from ${chain?.first_bad_id} on can't be trusted`}
                  </p>
                </div>
              </div>

              <p className="mt-4 text-[13px] leading-5 text-fg2">
                Chain head{chainHead?.id ? `, record ${chainHead.id}` : ""}
              </p>
              <p className="mt-1 grid grid-cols-4 gap-x-2 rounded-lg bg-sunk px-3 py-2 font-mono text-xs leading-5 tabular-nums text-fg2">
                {((chainHead?.entry_hash || "").match(/.{1,8}/g) || ["—"]).map((part, i) => (
                  <span key={i}>{part}</span>
                ))}
              </p>
              <p className="mt-2 text-[13px] leading-5 text-fg3">
                Note this hash somewhere outside the server. If it ever changes for an old record, the log was rewritten
              </p>
            </Card>
          </section>

          <section className="grid gap-6 xl:grid-cols-2">
            <Card title="High-risk alerts" meta={highRisk.length ? `${highRisk.length} in the last ${records.length} verdicts` : undefined}>
              {highRisk.length === 0 ? (
                <p className="py-4 text-[13px] leading-5 text-fg3">No high-risk verdicts in this window</p>
              ) : (
                <ul className="-mx-2 divide-y">
                  {highRisk.slice(0, 8).map((r) => (
                    <li key={r.id} className="grid grid-cols-[96px_1fr_auto] items-baseline gap-3 px-2 py-3">
                      <span className="font-mono text-xs tabular-nums text-fg2">{formatTime(r.timestamp_utc)}</span>
                      <div className="min-w-0 text-[13px] leading-5">
                        <p className="text-fg">
                          {SCENARIOS[r.scenario] || "Scenario not set"}
                          {r.escalated ? <span className="text-fg3"> · escalated</span> : null}
                          {parseList(r.threat_matches).length > 0 && (
                            <span className="text-highrisk"> · {parseList(r.threat_matches).join(", ")}</span>
                          )}
                        </p>
                        <div className="mt-1 text-fg2">
                          <Checks record={r} />
                        </div>
                      </div>
                      <HashStamp hash={r.entry_hash} />
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Threat-intel matches" meta="Caller numbers and links that matched a known-bad indicator">
              {threatRows.length === 0 ? (
                <p className="py-4 text-[13px] leading-5 text-fg3">No matches in this window</p>
              ) : (
                <table className="w-full text-[13px] leading-5">
                  <thead>
                    <tr className="text-left text-fg3">
                      <th className="pb-2 font-normal">Indicator</th>
                      <th className="pb-2 text-right font-normal">Matches</th>
                      <th className="pb-2 pl-6 font-normal">Last seen</th>
                      <th className="pb-2 font-normal">Last verdict</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y border-t">
                    {threatRows.map((t) => (
                      <tr key={t.id}>
                        <td className="py-2 font-mono text-fg">{t.id}</td>
                        <td className="py-2 text-right font-mono tabular-nums text-fg">{t.count}</td>
                        <td className="py-2 pl-6 font-mono tabular-nums text-fg2">{formatDateTime(t.last)}</td>
                        <td className="py-2">
                          <VerdictTag verdict={t.lastVerdict} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
              <p className="mt-3 text-[13px] leading-5 text-fg3">Only the indicator ID is logged, never the caller's number or link</p>
            </Card>
          </section>

          <Card title="Recent verdicts" meta="Newest first. Scores only; no audio, images or caller details are logged">
            {records.length === 0 ? (
              <p className="py-4 text-[13px] leading-5 text-fg3">No verdicts logged yet</p>
            ) : (
              <div className="-mx-5 overflow-x-auto">
                <table className="w-full min-w-[760px] text-[13px] leading-5">
                  <thead>
                    <tr className="text-left text-fg3">
                      <th className="px-5 pb-2 font-normal">Time</th>
                      <th className="pb-2 font-normal">Verdict</th>
                      <th className="pb-2 font-normal">Scenario</th>
                      <th className="pb-2 pr-6 text-right font-normal">Risk</th>
                      <th className="pb-2 font-normal">Checks</th>
                      <th className="px-5 pb-2 text-right font-normal">Record</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y border-t">
                    {visible.map((r) => (
                      <tr key={r.id} className="transition-colors duration-150 ease-out hover:bg-raised/50">
                        <td className="whitespace-nowrap px-5 py-2 font-mono tabular-nums text-fg2">
                          {formatDateTime(r.timestamp_utc)}
                        </td>
                        <td className="py-2 pr-4">
                          <VerdictTag verdict={r.verdict} />
                        </td>
                        <td className="whitespace-nowrap py-2 pr-4 text-fg2">{SCENARIOS[r.scenario] || "—"}</td>
                        <td className="py-2 pr-6 text-right font-mono tabular-nums text-fg">{pct(r.fraud_risk_score)}</td>
                        <td className="py-2 pr-4 text-fg2">
                          <Checks record={r} />
                          {parseList(r.threat_matches).length > 0 && (
                            <span className="font-mono text-xs text-highrisk">
                              {" "}
                              {parseList(r.threat_matches).join(", ")}
                            </span>
                          )}
                        </td>
                        <td className="px-5 py-2 text-right">
                          <HashStamp hash={r.entry_hash} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {records.length > 20 && (
              <Button variant="quiet" className="mt-3" onClick={() => setShowAll((v) => !v)}>
                {showAll ? "Show the latest 20" : `Show all ${records.length}`}
              </Button>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};

export default SecurityView;
