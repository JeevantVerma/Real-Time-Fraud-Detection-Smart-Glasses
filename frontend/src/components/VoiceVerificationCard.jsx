import { useEffect, useRef, useState } from "react";
import { AudioLines, Mic } from "lucide-react";
import { Button, Card, Details, Notice, Score } from "./ui.jsx";
import { describeError, uploadVoice } from "../services/api.js";
import { humanize, pct, scoreTone } from "../lib/verdicts.js";

// Graded, honest labels from the backend: a score just under the genuine line is
// "borderline", not an attack, and no band claims a confirmed attack type.
const RECORD_SECONDS = 5;

const encodeWav = (samples, sampleRate) => {
  const numChannels = 1;
  const numFrames = samples.length;
  const bytesPerSample = 2;
  const blockAlign = numChannels * bytesPerSample;
  const buffer = new ArrayBuffer(44 + numFrames * blockAlign);
  const view = new DataView(buffer);

  const writeString = (offset, value) => {
    for (let i = 0; i < value.length; i += 1) {
      view.setUint8(offset + i, value.charCodeAt(i));
    }
  };

  writeString(0, "RIFF");
  view.setUint32(4, 36 + numFrames * blockAlign, true);
  writeString(8, "WAVE");
  writeString(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, numChannels, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * blockAlign, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, 16, true);
  writeString(36, "data");
  view.setUint32(40, numFrames * blockAlign, true);

  let offset = 44;
  for (let i = 0; i < numFrames; i += 1) {
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, clamped * 0x7fff, true);
    offset += 2;
  }

  return buffer;
};

const VoiceVerificationCard = ({ onComplete, onScore }) => {
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [recording, setRecording] = useState(false);
  const [timeLeft, setTimeLeft] = useState(RECORD_SECONDS);
  const [audioFile, setAudioFile] = useState(null);

  useEffect(() => {
    if (!recording) return;

    if (timeLeft <= 0) {
      mediaRecorderRef.current?.stop();
      return;
    }

    const timer = setTimeout(() => {
      setTimeLeft((current) => current - 1);
    }, 1000);

    return () => clearTimeout(timer);
  }, [recording, timeLeft]);

  const startRecording = async () => {
    setError("");
    setResult(null);
    setAudioFile(null);
    onScore?.(null);
    onComplete?.(false);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      chunksRef.current = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());

        try {
          if (!chunksRef.current.length) {
            setError("No audio came from the microphone");
            return;
          }

          const blob = new Blob(chunksRef.current, { type: "audio/webm" });
          const arrayBuffer = await blob.arrayBuffer();
          const audioContext = new AudioContext();
          const audioBuffer = await audioContext.decodeAudioData(arrayBuffer);
          const channelCount = audioBuffer.numberOfChannels;
          const length = audioBuffer.length;
          const mixed = new Float32Array(length);

          for (let channel = 0; channel < channelCount; channel += 1) {
            const data = audioBuffer.getChannelData(channel);
            for (let i = 0; i < length; i += 1) {
              mixed[i] += data[i] / channelCount;
            }
          }

          const wavBuffer = encodeWav(mixed, audioBuffer.sampleRate);
          const wavBlob = new Blob([wavBuffer], { type: "audio/wav" });
          const file = new File([wavBlob], `voice-${Date.now()}.wav`, {
            type: "audio/wav",
          });
          setAudioFile(file);
        } catch {
          setError("Couldn't read the recording. Try again");
        } finally {
          setRecording(false);
          setTimeLeft(RECORD_SECONDS);
        }
      };

      mediaRecorderRef.current = mediaRecorder;
      setRecording(true);
      setTimeLeft(RECORD_SECONDS);
      mediaRecorder.start(250);
    } catch {
      setError("Microphone access was denied or no microphone was found");
    }
  };

  const analyzeVoice = async () => {
    if (!audioFile) return;

    setError("");
    setLoading(true);

    try {
      const data = await uploadVoice(audioFile);
      setResult(data);
      onScore?.(typeof data.voice_liveness_score === "number" ? data.voice_liveness_score : null);
      onComplete?.(true);
    } catch (err) {
      setError(describeError(err));
      onComplete?.(false);
    } finally {
      setLoading(false);
    }
  };

  const score = result?.voice_liveness_score;
  const details = result?.details
    ? [
        ["HF ratio", result.details.high_frequency_ratio],
        ["Centroid std", result.details.spectral_centroid_std],
        ["Energy var", result.details.energy_variance],
        ["Model score", result.details.model_score],
      ]
    : [];

  return (
    <Card title="Voice liveness" meta="AI voice clone or replayed recording, from a 5 s sample">
      <Score
        value={result ? pct(score, 1) : null}
        tone={scoreTone(score)}
        status={result && humanize(result.spoof_type)}
        placeholder={
          recording
            ? `Recording, ${timeLeft} s left`
            : loading
            ? "Checking the sample"
            : audioFile
            ? "Sample ready to check"
            : "Record a sample first"
        }
      />
      {result?.spoof_type_description && (
        <p className="mt-3 text-[13px] leading-5 text-fg2">{result.spoof_type_description}</p>
      )}
      {details.length > 0 && <Details items={details} />}

      <div className="mt-4 flex flex-wrap gap-2">
        <Button onClick={startRecording} disabled={recording}>
          <Mic size={16} strokeWidth={1.5} />
          {recording ? `Recording ${timeLeft} s` : "Record sample"}
        </Button>
        <Button variant="primary" onClick={analyzeVoice} disabled={loading || recording || !audioFile}>
          <AudioLines size={16} strokeWidth={1.5} />
          {loading ? "Checking" : "Check voice"}
        </Button>
      </div>
      {error && <Notice tone="error" className="mt-3">{error}</Notice>}
    </Card>
  );
};

export default VoiceVerificationCard;
