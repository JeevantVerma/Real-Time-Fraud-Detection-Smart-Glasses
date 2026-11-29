import { useState } from "react";
import { Camera, ScanFace } from "lucide-react";
import { Button, Card, Details, Notice, Score } from "./ui.jsx";
import { describeError, uploadFace } from "../services/api.js";
import { humanize, pct, scoreTone } from "../lib/verdicts.js";

// Graded, honest labels from the backend: a borderline score is not shown as an
// attack, and the "atypical" bands describe what was measured, not a confirmed attack.
const FaceVerificationCard = ({ onCapture, onComplete, onScore }) => {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const handleCapture = () => {
    const captured = onCapture?.();
    if (!captured) {
      setError("No frame from the camera. Allow camera access and try again");
      return;
    }
    setError("");
    setResult(null);
    setFile(captured);
    onScore?.(null);
    onComplete?.(false);
  };

  const handleAnalyze = async () => {
    if (!file) return;
    setError("");
    setLoading(true);
    try {
      const data = await uploadFace(file);
      setResult(data);
      onScore?.(typeof data.face_liveness_score === "number" ? data.face_liveness_score : null);
      onComplete?.(true);
    } catch (err) {
      setError(describeError(err));
      onComplete?.(false);
    } finally {
      setLoading(false);
    }
  };

  const score = result?.face_liveness_score;
  const details = Object.entries(result?.details || {})
    .filter(([, v]) => typeof v === "number" || typeof v === "string")
    .slice(0, 4)
    .map(([k, v]) => [humanize(k), v]);

  return (
    <Card title="Face liveness" meta="Deepfake, printed photo or screen replay">
      <Score
        value={result ? pct(score, 1) : null}
        tone={scoreTone(score)}
        status={result && (score == null ? "No face found" : humanize(result.liveness_status))}
        placeholder={loading ? "Checking the frame" : file ? "Frame ready to check" : "Capture a frame first"}
      />
      {result?.liveness_status_description && (
        <p className="mt-3 text-[13px] leading-5 text-fg2">{result.liveness_status_description}</p>
      )}
      {details.length > 0 && <Details items={details} />}

      <div className="mt-4 flex flex-wrap gap-2">
        <Button onClick={handleCapture}>
          <Camera size={16} strokeWidth={1.5} />
          Capture frame
        </Button>
        <Button variant="primary" onClick={handleAnalyze} disabled={loading || !file}>
          <ScanFace size={16} strokeWidth={1.5} />
          {loading ? "Checking" : "Check liveness"}
        </Button>
      </div>
      {error && <Notice tone="error" className="mt-3">{error}</Notice>}
    </Card>
  );
};

export default FaceVerificationCard;
