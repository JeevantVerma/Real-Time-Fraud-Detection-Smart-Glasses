#ifndef EDGE_VOICE_H
#define EDGE_VOICE_H

#include <cstddef>
#include <cstdint>

// On-device voice feature extraction + the deployed voice classifier (TinyML).
// Mirrors backend/utils/anti_spoofing.py:voice_features and
// backend/utils/voice_model.py step by step, using the constants generated into
// edge_params.h, so the glasses and the server score a clip the same way.
// Plain C++ (no Arduino dependency) so it can be checked against the server on a
// PC first — see firmware/tools/test_edge_voice.cpp.

struct VoiceFeatures {
  bool ok = false;            // false: allocation failed or clip too short
  double hfRatio = 0;         // energy above 7 kHz / total energy
  double centroidStd = 0;     // std of the spectral centroid over 512-sample frames
  double energyVariance = 0;  // variance of normalised per-frame energy
  double rms = 0;
};

struct VoiceScore {
  bool speech = false;   // false: silence / no speech-like variation -> no score
  double modelScore = 0; // raw logistic-regression score
  double liveness = 0;   // 0..1, threshold-aligned to the server's 0.65 flag line
};

// pcm: 16-bit mono samples at EDGE_SAMPLE_RATE.
VoiceFeatures extractVoiceFeatures(const int16_t *pcm, size_t n);
VoiceScore classifyVoice(const VoiceFeatures &f);

#endif
