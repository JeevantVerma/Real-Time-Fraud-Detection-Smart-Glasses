import { useState } from "react";
import { FileImage, IdCard } from "lucide-react";
import { Button, Card, Details, Notice, Row, Score } from "./ui.jsx";
import { describeError, uploadDocument, uploadFaceToIdSync } from "../services/api.js";
import { humanize, pct, scoreTone } from "../lib/verdicts.js";

// Graded, honest labels from the backend: a borderline document is "review
// recommended", not tampered.
const DocumentVerificationCard = ({ liveFaceFile, onComplete, onScore }) => {
  const [docFile, setDocFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [docResult, setDocResult] = useState(null);
  const [syncResult, setSyncResult] = useState(null);
  const [syncNote, setSyncNote] = useState("");

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      setDocFile(e.target.files[0]);
      setError("");
      setDocResult(null);
      setSyncResult(null);
      setSyncNote("");
      onScore?.({ docAuthenticityScore: null, faceIdMatchScore: null });
    }
  };

  const analyzeDocument = async () => {
    if (!docFile) return;
    setError("");
    setSyncNote("");
    setLoading(true);

    try {
      const data = await uploadDocument(docFile);
      setDocResult(data);

      // Face-to-ID only runs against a face captured in this same session. Without one,
      // or if matching fails, the match is "not checked", never an assumed score.
      let matchScore = null;
      if (liveFaceFile) {
        try {
          const syncData = await uploadFaceToIdSync(liveFaceFile, docFile);
          setSyncResult(syncData);
          matchScore = typeof syncData.face_id_match_score === "number" ? syncData.face_id_match_score : null;
        } catch (err) {
          setSyncNote(`Face-to-ID match failed: ${describeError(err)}`);
        }
      } else {
        setSyncNote("Capture a face frame to also match it against this ID");
      }

      onScore?.({
        docAuthenticityScore:
          typeof data.doc_authenticity_score === "number" ? data.doc_authenticity_score : null,
        faceIdMatchScore: matchScore,
      });
      onComplete?.(true);
    } catch (err) {
      setError(describeError(err));
      onComplete?.(false);
    } finally {
      setLoading(false);
    }
  };

  const score = docResult?.doc_authenticity_score;
  const match = syncResult?.face_id_match_score;
  const details = Object.entries(docResult?.details || {})
    .filter(([, v]) => typeof v === "number" || typeof v === "string")
    .slice(0, 4)
    .map(([k, v]) => [humanize(k), v]);

  return (
    <Card title="ID document" meta="Tampering check, and a match against the captured face">
      <Score
        value={docResult ? pct(score, 1) : null}
        tone={scoreTone(score)}
        status={docResult && humanize(docResult.authenticity_status)}
        placeholder={loading ? "Checking the document" : docFile ? "Document ready to check" : "Choose an ID image first"}
      />
      {docResult?.authenticity_status_description && (
        <p className="mt-3 text-[13px] leading-5 text-fg2">{docResult.authenticity_status_description}</p>
      )}
      {details.length > 0 && <Details items={details} />}

      {docResult && (
        <div className="mt-3 border-t">
          <Row label="Face ↔ ID match" tone={scoreTone(match)}>
            {syncResult
              ? match == null
                ? "Not evaluated"
                : `${pct(match, 1)} · ${syncResult.verified_identity ? "match" : "no match"}`
              : "Not checked"}
          </Row>
        </div>
      )}
      {syncNote && <p className="mt-1 text-[13px] leading-5 text-fg3">{syncNote}</p>}

      <div className="mt-4 flex flex-wrap gap-2">
        <label className="inline-flex h-9 max-w-full cursor-pointer items-center gap-2 rounded-lg border bg-raised px-4 text-[13px] font-medium text-fg transition-colors duration-150 ease-out hover:bg-[#2a2a2d] focus-within:outline focus-within:outline-2 focus-within:outline-accent">
          <FileImage size={16} strokeWidth={1.5} className="shrink-0" />
          <span className="truncate">{docFile ? docFile.name : "Choose ID image"}</span>
          <input type="file" accept="image/*" className="sr-only" onChange={handleFileChange} />
        </label>
        <Button variant="primary" onClick={analyzeDocument} disabled={loading || !docFile}>
          <IdCard size={16} strokeWidth={1.5} />
          {loading ? "Checking" : "Check document"}
        </Button>
      </div>
      {error && <Notice tone="error" className="mt-3">{error}</Notice>}
    </Card>
  );
};

export default DocumentVerificationCard;
