"""Anti-spoofing and liveness detection utility module.

Provides algorithmic and signal-analysis models for:
1. Voice Anti-Spoofing (AI Voice Clone, TTS, and Replay Detection)
2. Facial Liveness & Deepfake Detection (Spatial-frequency, FFT, Chromaticity, and Edge blending analysis)
3. Document Forgery & Tampering Verification (Error Level Analysis, ID Face Extraction)
"""

import os
import cv2
import numpy as np
import scipy.signal
import soundfile as sf
from PIL import Image, ImageChops, ImageEnhance

_FACE_CASCADE = None


def _get_face_cascade() -> cv2.CascadeClassifier:
    """Lazily load the shared Haar cascade used for face-presence gating."""
    global _FACE_CASCADE
    if _FACE_CASCADE is None:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        _FACE_CASCADE = cv2.CascadeClassifier(cascade_path)
    return _FACE_CASCADE


def voice_features(data: np.ndarray, sample_rate: int) -> tuple:
    """Raw (unrounded) heuristic voice features: (hf_ratio, centroid_std, energy_variance).

    Shared by analyze_voice_liveness and the evaluation ablation that learns
    weights for these same features (training/voice/heuristic_logreg.py).
    """
    # 1. High-Frequency Harmonic Ratio Analysis
    # Synthetic TTS voice clones often attenuate or artifact frequencies above 7kHz
    nyquist = sample_rate / 2.0
    cutoff_hf = min(7000.0, nyquist - 100.0)
    
    b_hf, a_hf = scipy.signal.butter(4, cutoff_hf / nyquist, btype="highpass")
    hf_signal = scipy.signal.filtfilt(b_hf, a_hf, data)
    
    total_energy = np.sum(data ** 2) + 1e-9
    hf_energy = np.sum(hf_signal ** 2)
    hf_ratio = hf_energy / total_energy

    # 2. Spectral Centroid and Spectral Rolloff Consistency
    frequencies, times, spec = scipy.signal.spectrogram(data, fs=sample_rate, nperseg=512)
    spec_energy = np.sum(spec, axis=0) + 1e-9
    
    # Spectral Centroid (mean frequency weighted by energy)
    spectral_centroid = np.sum(frequencies[:, np.newaxis] * spec, axis=0) / spec_energy
    centroid_std = float(np.std(spectral_centroid))

    # 3. Short-Time Energy Variance (Micro-jitter/shimmer check)
    frame_energy = np.sum(spec ** 2, axis=0)
    energy_variance = float(np.var(frame_energy / (np.max(frame_energy) + 1e-9)))
    return float(hf_ratio), centroid_std, energy_variance


def analyze_voice_liveness(audio_path: str) -> dict:
    """Analyze audio file for AI voice cloning, TTS synthesis, and replay attack indicators.

    Returns dict with voice_liveness_score (0..1), is_spoof, spoof_type, and details.
    """
    try:
        data, sample_rate = sf.read(audio_path, dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)

        if len(data) == 0:
            raise ValueError("Empty audio signal")

        hf_ratio, centroid_std, energy_variance = voice_features(data, sample_rate)

        # 4. Score Calculation based on acoustic cues
        # Natural human speech has rich micro-variations (jitter/shimmer) and high-frequency harmonics
        # Artificial voice clones display unnaturally uniform spectral roll-offs or suppressed high frequencies
        liveness_score = 0.5

        # Heuristic scoring calibration
        if hf_ratio > 0.005 and centroid_std > 300:
            liveness_score += 0.35
        elif hf_ratio > 0.001:
            liveness_score += 0.20
        else:
            liveness_score -= 0.25

        if energy_variance > 0.01:
            liveness_score += 0.15
        else:
            liveness_score -= 0.20

        liveness_score = float(np.clip(liveness_score, 0.05, 0.98))

        # Graded, honest labeling instead of a hard genuine/spoof cutoff with
        # confidently-named attack types. The old logic split on a single
        # hf_ratio threshold and called the result "REPLAY_ATTACK" or
        # "AI_SYNTHETIC_VOICE_CLONE" — that's not real forensic evidence of
        # either mechanism, just a low-vs-lower bucket. This describes what
        # was actually measured and hedges accordingly. A borderline band
        # also exists so a score of 0.64 doesn't get the same confident
        # treatment as a score of 0.05.
        is_spoof = liveness_score < 0.65
        if liveness_score >= 0.65:
            spoof_type = "LIKELY_GENUINE"
            spoof_type_description = "Spectral profile is consistent with genuine live speech."
        elif liveness_score >= 0.50:
            spoof_type = "BORDERLINE_CLOSE_TO_GENUINE"
            spoof_type_description = "Close to the genuine threshold — recommend a manual re-check rather than an automatic decision."
        elif liveness_score >= 0.30:
            spoof_type = "ATYPICAL_SPECTRAL_PROFILE"
            spoof_type_description = "Reduced high-frequency content or unusually low variation detected. This may indicate synthetic or replayed audio, or a capture device with limited frequency response — not confirmed as either."
        else:
            spoof_type = "STRONG_SPOOFING_INDICATORS"
            spoof_type_description = "Multiple heuristic signals (high-frequency content, spectral variation, energy variance) are all well outside the genuine range."

        return {
            "voice_liveness_score": round(liveness_score, 2),
            "is_spoof": is_spoof,
            "spoof_type": spoof_type,
            "spoof_type_description": spoof_type_description,
            "details": {
                "high_frequency_ratio": round(float(hf_ratio), 5),
                "spectral_centroid_std": round(centroid_std, 2),
                "energy_variance": round(energy_variance, 4),
            },
        }
    except Exception as exc:
        # Fallback for unexpected format errors
        return {
            "voice_liveness_score": 0.50,
            "is_spoof": True,
            "spoof_type": "ANALYSIS_ERROR",
            "spoof_type_description": "Audio could not be analyzed (unexpected format or decoding error).",
            "details": {"error": str(exc)},
        }


def face_features(img):
    """Raw face heuristic features on the largest Haar-detected face, or None if no face.

    Returns (laplacian_var, freq_ratio, chroma_var, faces_found). Shared by
    analyze_facial_liveness and the evaluation ablation that learns weights for
    these same features (training/face/face_heuristics.py).
    """
    full_gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = _get_face_cascade().detectMultiScale(full_gray, scaleFactor=1.1, minNeighbors=4)
    if len(faces) == 0:
        return None

    # If more than one face is in frame, analyze the largest — the subject
    # closest to camera — rather than an arbitrary detection-order index.
    fx, fy, fw, fh = max(faces, key=lambda f: f[2] * f[3])

    # Pad the crop so liveness cues near the face edge (hairline, jaw) aren't clipped.
    pad_x, pad_y = int(fw * 0.15), int(fh * 0.15)
    x0, y0 = max(0, fx - pad_x), max(0, fy - pad_y)
    x1, y1 = min(img.shape[1], fx + fw + pad_x), min(img.shape[0], fy + fh + pad_y)
    img = img[y0:y1, x0:x1]
    gray = full_gray[y0:y1, x0:x1]

    # 1. Laplacian Variance (Blur & Focus check for Screen Replay / Print Attack)
    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    # 2. Fast Fourier Transform (FFT) High-Frequency Decay
    # Generative AI (GANs/Deepfakes) often leave high-frequency grid artifacts or over-smoothed spectrum
    f = np.fft.fft2(gray)
    fshift = np.fft.fftshift(f)
    magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1e-9)

    h, w = gray.shape
    cy, cx = h // 2, w // 2
    # Radius for high frequency
    r = min(h, w) // 4
    mask = np.ones((h, w), np.uint8)
    cv2.circle(mask, (cx, cy), r, 0, -1)
    
    high_freq_energy = np.mean(magnitude_spectrum[mask == 1])
    low_freq_energy = np.mean(magnitude_spectrum[mask == 0]) + 1e-9
    freq_ratio = float(high_freq_energy / low_freq_energy)

    # 3. YCrCb Chromaticity Variance (Skin Reflectance Liveness Check)
    ycrcb = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
    cr_var = float(np.var(ycrcb[:, :, 1]))
    cb_var = float(np.var(ycrcb[:, :, 2]))
    chroma_var = cr_var + cb_var

    return laplacian_var, freq_ratio, chroma_var, len(faces)


def analyze_facial_liveness(image_path: str) -> dict:
    """Analyze face image for AI Deepfake (GAN/Diffusion), screen replay, or print presentation attack.

    Returns dict with face_liveness_score (0..1), is_deepfake, liveness_status, and details.
    """
    img = cv2.imread(image_path)
    if img is None:
        return {
            "face_liveness_score": 0.0,
            "is_deepfake": True,
            "liveness_status": "INVALID_IMAGE",
            "liveness_status_description": "Image file could not be read.",
            "details": {"error": "Could not read image file"},
        }

    # 0. Face-presence gate — without this, the heuristics below happily score
    # blank walls or empty frames. No face means the interaction can't be
    # verified, so this fails closed rather than defaulting to "genuine".
    feats = face_features(img)
    if feats is None:
        return {
            "face_liveness_score": 0.05,
            "is_deepfake": True,
            "liveness_status": "NO_FACE_DETECTED",
            "liveness_status_description": "No face was detected in frame.",
            "details": {"faces_found": 0, "multiple_faces_detected": False},
        }
    laplacian_var, freq_ratio, chroma_var, faces_found = feats
    multiple_faces_detected = faces_found > 1

    # 4. Score Calculation
    liveness_score = 0.50

    # Screen replay check (extreme high or low blur)
    if laplacian_var > 100 and laplacian_var < 1500:
        liveness_score += 0.25
    elif laplacian_var <= 50:
        # Heavily blurred / screen capture artifact
        liveness_score -= 0.30
    else:
        liveness_score += 0.10

    # FFT frequency check
    if freq_ratio > 0.40 and freq_ratio < 0.85:
        liveness_score += 0.20
    else:
        # Deepfake / GAN frequency anomaly
        liveness_score -= 0.20

    # Chromatic skin reflectance check
    if chroma_var > 30 and chroma_var < 500:
        liveness_score += 0.15
    else:
        liveness_score -= 0.15

    liveness_score = float(np.clip(liveness_score, 0.05, 0.98))

    # Same graded, honest labeling as the voice module — see the comment
    # there. The old logic split on a single laplacian_var threshold and
    # named a specific attack ("SCREEN_REPLAY_ATTACK"); this describes the
    # measurement instead of asserting a mechanism we can't actually confirm.
    is_deepfake = liveness_score < 0.65
    if liveness_score >= 0.65:
        liveness_status = "LIKELY_GENUINE"
        liveness_status_description = "Sharpness, frequency, and color-variance checks are all consistent with a live face."
    elif liveness_score >= 0.50:
        liveness_status = "BORDERLINE_CLOSE_TO_GENUINE"
        liveness_status_description = "Close to the genuine threshold — recommend a manual re-check rather than an automatic decision."
    elif liveness_score >= 0.30:
        liveness_status = "ATYPICAL_VISUAL_PROFILE"
        liveness_status_description = "Unusual blur, frequency, or color-variance characteristics detected. This may indicate a screen replay, printed photo, or deepfake — not confirmed as any specific one."
    else:
        liveness_status = "STRONG_PRESENTATION_ATTACK_INDICATORS"
        liveness_status_description = "Multiple heuristic signals (sharpness, frequency spectrum, color variance) are all well outside the live-face range."

    return {
        "face_liveness_score": round(liveness_score, 2),
        "is_deepfake": is_deepfake,
        "liveness_status": liveness_status,
        "liveness_status_description": liveness_status_description,
        "details": {
            "laplacian_variance": round(laplacian_var, 2),
            "fft_frequency_ratio": round(freq_ratio, 3),
            "chroma_variance": round(chroma_var, 2),
            "faces_found": faces_found,
            "multiple_faces_detected": multiple_faces_detected,
        },
    }


def document_features(image_path, img):
    """Raw document heuristic features: (ela_std, ela_mean, faces_found).

    Shared by analyze_document_authenticity and the evaluation ablation that learns
    weights for these same features (training/document/doc_heuristics.py).
    """
    # 1. Error Level Analysis (ELA) for JPEG Compression Grid Disparity
    ela_temp_path = image_path + ".ela.tmp.jpg"
    try:
        # Save compressed version at 90% quality
        cv2.imwrite(ela_temp_path, img, [int(cv2.IMWRITE_JPEG_QUALITY), 90])

        orig_pil = Image.open(image_path).convert("RGB")
        compressed_pil = Image.open(ela_temp_path).convert("RGB")

        # Compute difference
        ela_img = ImageChops.difference(orig_pil, compressed_pil)

        # Scale difference
        extrema = ela_img.getextrema()
        max_diff = max([ex[1] for ex in extrema]) or 1
        scale = 255.0 / max_diff
        ela_img = ImageEnhance.Brightness(ela_img).enhance(scale)

        ela_arr = np.array(ela_img)
        ela_std = float(np.std(ela_arr))
        ela_mean = float(np.mean(ela_arr))
    finally:
        if os.path.exists(ela_temp_path):
            os.remove(ela_temp_path)

    # 2. ID Document Detection (portrait presence check only — nothing is saved to disk)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = _get_face_cascade().detectMultiScale(gray, scaleFactor=1.1, minNeighbors=4)
    return ela_std, ela_mean, len(faces)


def analyze_document_authenticity(image_path: str) -> dict:
    """Analyze official document / ID card for digital tampering and forgery using Error Level Analysis (ELA).

    Returns dict with doc_authenticity_score (0..1), is_tampered, document_type, and detected face crop.
    """
    img = cv2.imread(image_path)
    if img is None:
        return {
            "doc_authenticity_score": 0.0,
            "is_tampered": True,
            "authenticity_status": "INVALID_IMAGE",
            "authenticity_status_description": "Image file could not be read.",
            "document_type": "UNKNOWN",
            "details": {"error": "Invalid image file"},
        }

    ela_std, ela_mean, faces_found = document_features(image_path, img)
    has_id_portrait = faces_found > 0
    multiple_faces_detected = faces_found > 1

    # 3. Authenticity Score Calculation
    # Un-edited physical ID photos have uniform ELA variance across the card.
    # Digital copy-paste / text editing creates localized high ELA std dev (> 65.0).
    authenticity_score = 0.85

    if ela_std > 65.0 or ela_mean > 45.0:
        authenticity_score -= 0.40  # High tampering suspicion
    elif ela_std > 50.0:
        authenticity_score -= 0.15

    if not has_id_portrait:
        authenticity_score -= 0.10  # Missing standard ID portrait

    authenticity_score = float(np.clip(authenticity_score, 0.10, 0.99))

    # Same graded, honest labeling as the voice and face modules.
    is_tampered = authenticity_score < 0.65
    if authenticity_score >= 0.65:
        authenticity_status = "LIKELY_AUTHENTIC"
        authenticity_status_description = "Compression-error pattern is consistent with an unedited document."
    elif authenticity_score >= 0.50:
        authenticity_status = "BORDERLINE_REVIEW_RECOMMENDED"
        authenticity_status_description = "Close to the authenticity threshold — recommend a manual re-check rather than an automatic decision."
    elif authenticity_score >= 0.30:
        authenticity_status = "ATYPICAL_COMPRESSION_PROFILE"
        authenticity_status_description = "Uneven error-level pattern detected. This may indicate localized digital editing — not confirmed as tampering on its own."
    else:
        authenticity_status = "STRONG_TAMPERING_INDICATORS"
        authenticity_status_description = "Error-level variance is well outside the range expected for an unedited document."

    return {
        "doc_authenticity_score": round(authenticity_score, 2),
        "is_tampered": is_tampered,
        "authenticity_status": authenticity_status,
        "authenticity_status_description": authenticity_status_description,
        "document_type": "IDENTITY_CARD" if has_id_portrait else "OFFICIAL_DOCUMENT",
        "has_id_portrait": has_id_portrait,
        "details": {
            "ela_std": round(ela_std, 2),
            "ela_mean": round(ela_mean, 2),
            "faces_found": faces_found,
            "multiple_faces_detected": multiple_faces_detected,
        },
    }
