import Webcam from "react-webcam";
import { Card } from "./ui.jsx";

const LiveFeedCard = ({ webcamRef, lastCapture }) => (
  <Card
    title="Camera"
    meta="Browser webcam, standing in for the glasses camera"
    aside={
      <span className="shrink-0 font-mono text-xs leading-5 text-fg3">
        {lastCapture ? `Frame ${lastCapture.toLocaleTimeString()}` : "No frame yet"}
      </span>
    }
  >
    <div className="overflow-hidden rounded-xl border bg-sunk">
      <Webcam
        ref={webcamRef}
        audio={false}
        screenshotFormat="image/jpeg"
        className="block aspect-video w-full object-cover"
        videoConstraints={{ facingMode: "user" }}
      />
    </div>
  </Card>
);

export default LiveFeedCard;
