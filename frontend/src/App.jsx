import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { DEV_OVERRIDES } from "./dev/overrides.js";
import Navbar from "./components/Navbar.jsx";
import LiveFeedCard from "./components/LiveFeedCard.jsx";
import FaceVerificationCard from "./components/FaceVerificationCard.jsx";
import VoiceVerificationCard from "./components/VoiceVerificationCard.jsx";
import DocumentVerificationCard from "./components/DocumentVerificationCard.jsx";
import RiskAnalysisCard from "./components/RiskAnalysisCard.jsx";
import SecurityView from "./components/SecurityView.jsx";

const dataUrlToFile = (dataUrl, filename) => {
  const [metadata, encoded] = dataUrl.split(",");
  const mime = metadata.match(/:(.*?);/)[1];
  const binary = atob(encoded);
  const array = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    array[i] = binary.charCodeAt(i);
  }
  return new File([array], filename, { type: mime });
};

// DEV ONLY: in a production build DEV_OVERRIDES is the constant false, so this import is dropped.
const DevOverridePanel = DEV_OVERRIDES ? lazy(() => import("./dev/DevOverridePanel.jsx")) : null;

const tabFromHash = () => (window.location.hash === "#security" ? "security" : "checks");

const App = () => {
  const [tab, setTab] = useState(tabFromHash);
  const webcamRef = useRef(null);
  const [lastCapture, setLastCapture] = useState(null);
  const [liveFaceFile, setLiveFaceFile] = useState(null);

  const [faceLivenessScore, setFaceLivenessScore] = useState(null);
  const [voiceLivenessScore, setVoiceLivenessScore] = useState(null);
  const [docAuthenticityScore, setDocAuthenticityScore] = useState(null);
  const [faceIdMatchScore, setFaceIdMatchScore] = useState(null);

  useEffect(() => {
    const onHash = () => setTab(tabFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const captureFace = () => {
    const screenshot = webcamRef.current?.getScreenshot();
    if (!screenshot) return null;
    const file = dataUrlToFile(screenshot, `face-${Date.now()}.jpg`);
    setLastCapture(new Date());
    setLiveFaceFile(file);
    return file;
  };

  const handleDocScores = ({ docAuthenticityScore, faceIdMatchScore }) => {
    setDocAuthenticityScore(docAuthenticityScore);
    setFaceIdMatchScore(faceIdMatchScore);
  };

  return (
    <div className="min-h-screen bg-page text-fg">
      {DevOverridePanel && (
        <Suspense fallback={null}>
          <DevOverridePanel />
        </Suspense>
      )}
      <Navbar tab={tab} onTab={setTab} />

      <main className="mx-auto max-w-[1440px] px-6 pb-16 pt-8 md:px-8">
        {/* Both pages stay mounted so the camera, recordings and scores survive a tab switch. */}
        <div hidden={tab !== "checks"}>
          <div className="mb-6">
            <h1 className="text-[28px] font-medium leading-9">Checks</h1>
            <p className="mt-1 text-[15px] leading-[22px] text-fg2">
              Run voice, face and ID checks on this computer, then fuse them into one verdict
            </p>
          </div>
          <section className="grid gap-6 lg:grid-cols-12">
            <div className="flex flex-col gap-6 lg:col-span-6">
              <LiveFeedCard webcamRef={webcamRef} lastCapture={lastCapture} />
              <DocumentVerificationCard liveFaceFile={liveFaceFile} onScore={handleDocScores} />
            </div>
            <div className="flex flex-col gap-6 lg:col-span-6">
              <FaceVerificationCard onCapture={captureFace} onScore={setFaceLivenessScore} />
              <VoiceVerificationCard onScore={setVoiceLivenessScore} />
              <RiskAnalysisCard
                faceLivenessScore={faceLivenessScore}
                voiceLivenessScore={voiceLivenessScore}
                docAuthenticityScore={docAuthenticityScore}
                faceIdMatchScore={faceIdMatchScore}
              />
            </div>
          </section>
        </div>

        {tab === "security" && <SecurityView />}
      </main>
    </div>
  );
};

export default App;
