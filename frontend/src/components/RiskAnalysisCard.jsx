import { useState } from "react";
import { GitMerge } from "lucide-react";
import { Button, Card, Notice, Row } from "./ui.jsx";
import { describeError, fetchRiskScore } from "../services/api.js";
import { MODALITIES, SCENARIOS, humanize, pct, scoreTone, verdictMeta } from "../lib/verdicts.js";

// A short tone on this computer, standing in for the wearer's alert.
const playAlertTone = (tone) => {
  try {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);
    const [type, freq, vol, secs] =
      tone === "CRITICAL_ALARM" ? ["sawtooth", 880, 0.3, 0.4]
      : tone === "WARNING_CHIME" ? ["triangle", 587.33, 0.2, 0.3]
      : ["sine", 440, 0.15, 0.15];
    osc.type = type;
    osc.frequency.setValueAtTime(freq, ctx.currentTime);
    gain.gain.setValueAtTime(vol, ctx.currentTime);
    osc.start();
    osc.stop(ctx.currentTime + secs);
  } catch (err) {
    console.error("Alert tone failed:", err);
  }
};

const SCENARIO_OPTIONS = [["", "Not set"], ...Object.entries(SCENARIOS)];

const RiskAnalysisCard = ({ faceLivenessScore, voiceLivenessScore, docAuthenticityScore, faceIdMatchScore }) => {
  const [scenario, setScenario] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [fusedInputs, setFusedInputs] = useState(null);

  const inputs = {
    voice_liveness: voiceLivenessScore,
    face_liveness: faceLivenessScore,
    face_id_match: faceIdMatchScore,
    doc_authenticity: docAuthenticityScore,
  };
  const anyScore = Object.values(inputs).some((v) => v !== null && v !== undefined);
  const canFuse = anyScore || Boolean(scenario);
  const key = JSON.stringify({ inputs, scenario });

  // The verdict no longer reflects what's on screen once a score or the scenario changes.
  const isStale = result !== null && fusedInputs !== null && fusedInputs !== key;

  const handleFuse = async () => {
    setError("");
    setLoading(true);
    try {
      // Only checks that ran are sent: a missing score means "not checked", not "genuine".
      const payload = Object.fromEntries(
        Object.entries(inputs)
          .filter(([, v]) => v !== null && v !== undefined)
          .map(([k, v]) => [`${k}_score`, v]),
      );
      if (scenario) payload.scenario = scenario;
      const data = await fetchRiskScore(payload);
      setResult(data);
      setFusedInputs(key);
      playAlertTone(data.audio_alert_tone);
    } catch (err) {
      setError(describeError(err));
    } finally {
      setLoading(false);
    }
  };

  const meta = verdictMeta(result?.verdict);
  const missing = result?.missing_checks || [];
  const threats = result?.threat_intel?.matches || [];

  return (
    <Card title="Fused verdict" meta="Combines the checks that ran. Checks that didn't run are left out, not counted as genuine">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-[13px] leading-5 text-fg2">Scenario</span>
        <div className="inline-flex rounded-lg border bg-sunk p-0.5" role="radiogroup" aria-label="Scenario">
          {SCENARIO_OPTIONS.map(([value, label]) => (
            <button
              key={value || "none"}
              type="button"
              role="radio"
              aria-checked={scenario === value}
              onClick={() => setScenario(value)}
              className={`h-8 rounded-md px-3 text-[13px] transition-colors duration-150 ease-out ${
                scenario === value ? "bg-raised text-fg shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]" : "text-fg3 hover:text-fg2"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-3 divide-y border-y">
        {Object.entries(MODALITIES).map(([k, label]) => (
          <Row key={k} label={label} tone={scoreTone(inputs[k])}>
            {inputs[k] === null || inputs[k] === undefined ? "Not checked" : pct(inputs[k], 1)}
          </Row>
        ))}
      </div>

      <div className="mt-4 flex items-center gap-3">
        <Button variant="primary" onClick={handleFuse} disabled={!canFuse || loading}>
          <GitMerge size={16} strokeWidth={1.5} />
          {loading ? "Fusing" : isStale ? "Fuse again" : "Fuse verdict"}
        </Button>
        {!canFuse && <span className="text-[13px] leading-5 text-fg3">Run a check or set the scenario first</span>}
      </div>

      {isStale && (
        <Notice tone="warn" className="mt-3">
          A score or the scenario changed after this verdict. Fuse again to include it
        </Notice>
      )}
      {error && <Notice tone="error" className="mt-3">{error}</Notice>}

      {result && (
        <div
          className={`enter mt-4 rounded-xl border p-4 ${isStale ? "opacity-60" : ""}`}
          style={{ backgroundColor: `${meta.hex}14`, borderColor: `${meta.hex}40` }}
        >
          <div className="flex items-center gap-3">
            <span className="h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: meta.hex }} />
            <p className="text-[22px] font-medium leading-7" style={{ color: meta.hex }}>
              {meta.label}
            </p>
          </div>
          <p className="mt-2 text-[15px] leading-[22px] text-fg">{result.recommended_action}</p>

          <div className="mt-3 border-t" style={{ borderColor: `${meta.hex}26` }}>
            <Row label="Fraud risk">{pct(result.fraud_risk_score, 1)}</Row>
            <Row label="Risk level" tone="text-fg2">
              {result.risk_level ? humanize(result.risk_level) : "—"}
              {result.escalated ? " · escalated" : ""}
              {result.borderline ? " · borderline" : ""}
            </Row>
            <Row label="Scenario" tone="text-fg2" mono={false}>
              {SCENARIOS[result.scenario] || "Not set"}
            </Row>
            {missing.length > 0 && (
              <Row label="Not checked" tone="text-caution" mono={false}>
                {missing.map((m) => MODALITIES[m] || m).join(", ")}
              </Row>
            )}
            {threats.length > 0 && (
              <Row label="Known-bad indicator" tone="text-highrisk">
                {threats.map((t) => t.id).join(", ")}
              </Row>
            )}
            <Row label="Alert tone" tone="text-fg3">
              {result.audio_alert_tone ? humanize(result.audio_alert_tone) : "None"}
            </Row>
          </div>
        </div>
      )}
    </Card>
  );
};

export default RiskAnalysisCard;
