#ifndef GATEWAY_H
#define GATEWAY_H

#include <cstddef>
#include <cstdint>

#include "edge_voice.h"

// Client for the phone gateway's glasses interface (POST /edge/cycle, header
// X-Device-Token). One call per cycle carries the on-device voice features and
// score, and optionally one JPEG with its kind ("face" / "document") and quality
// features. The gateway runs the server checks and fusion and answers with the
// verdict. Raw audio is only sent when EDGE_SEND_RAW_AUDIO is defined (test-set
// collection); in normal use no voice leaves the glasses.

struct GatewayResult {
  bool ok = false;               // false: gateway unreachable or bad answer
  const char *verdict = "";      // TRUSTED / NEEDS_SECONDARY_VERIFICATION / HIGH_RISK_IMPERSONATION / INSUFFICIENT_EVIDENCE
  const char *riskLevel = "";    // SAFE / SUSPICIOUS / FRAUD (may be empty)
};

struct EdgeImage {
  const uint8_t *jpg = nullptr;
  size_t len = 0;
  const char *kind = "face";
  float sharpness = 0;
  float brightness = 0;
};

// pcm/pcmCount are used only with EDGE_SEND_RAW_AUDIO. image may be null. idImage (may be null)
// is the ID card photographed in the same cycle (in person): the gateway sends it to the
// document check and, with the face image, to face-to-ID matching. f.ok == false sends no voice.
GatewayResult postEdgeCycle(const VoiceFeatures &f, const VoiceScore &s, const EdgeImage *image,
                            const int16_t *pcm, size_t pcmCount, const EdgeImage *idImage = nullptr);

// True when the wearer app's current session is 'in person'. Learned from /edge/ping and
// from every /edge/cycle reply (older gateways do not send it: then always false).
bool gatewayInPerson();

// GET /edge/ping — true if the gateway answers; also refreshes gatewayInPerson().
bool pingGateway();

#endif
