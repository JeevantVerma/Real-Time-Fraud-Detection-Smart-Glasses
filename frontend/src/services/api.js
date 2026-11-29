import axios from "axios";

// VITE_API_URL / VITE_API_KEY come from frontend/.env.local (see .env.example).
// The key is sent as X-API-Key on every call when the server has FDS_API_KEY set.
export const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
export const HAS_API_KEY = Boolean(import.meta.env.VITE_API_KEY);

const api = axios.create({
  baseURL: API_URL,
  headers: HAS_API_KEY ? { "X-API-Key": import.meta.env.VITE_API_KEY } : {},
});

// A short, human reason for a failed call.
export const describeError = (err) => {
  const status = err?.response?.status;
  if (status === 401) {
    return HAS_API_KEY
      ? "The server rejected the API key. Check VITE_API_KEY against the server's FDS_API_KEY"
      : "The server needs an API key. Set VITE_API_KEY in frontend/.env.local and restart the dev server";
  }
  if (!err?.response) return `Can't reach the analysis server at ${API_URL}`;
  return err.response.data?.detail || `Server error (HTTP ${status})`;
};

const upload = async (path, fields) => {
  const formData = new FormData();
  Object.entries(fields).forEach(([name, file]) => formData.append(name, file));
  const response = await api.post(path, formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return response.data;
};

export const uploadFace = (file) => upload("/face-check", { image: file });
export const uploadVoice = (file) => upload("/voice-check", { audio: file });
export const uploadDocument = (file) => upload("/document-check", { document: file });
export const uploadFaceToIdSync = (liveFile, idFile) =>
  upload("/face-to-id-sync", { live_image: liveFile, id_document: idFile });

export const fetchRiskScore = async (payload) => (await api.post("/risk-score", payload)).data;

// Security view
export const fetchSessions = async (limit = 100) =>
  (await api.get("/sessions", { params: { limit } })).data.sessions;
export const verifyChain = async () => (await api.get("/sessions/verify")).data;
export const fetchChainHead = async () => (await api.get("/sessions/head")).data;

export default api;
