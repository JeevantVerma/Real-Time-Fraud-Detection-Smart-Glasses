#ifdef USE_GATEWAY

#include "gateway.h"
#include "config.h"

#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <esp_heap_caps.h>
#include <cstring>

static const char *BOUNDARY = "----GlassesEdgeBoundary9xQ2k7";
static bool inPerson = false;  // from the gateway's last answer

bool gatewayInPerson() { return inPerson; }

static void noteScenario(JsonDocument &doc) {
  // Absent (older gateway) or null (no session) both mean "not in person".
  inPerson = doc["scenario"].is<const char *>() && strcmp(doc["scenario"].as<const char *>(), "in_person") == 0;
}

namespace {

// Appends to a PSRAM buffer sized up front.
struct Body {
  uint8_t *buf = nullptr;
  size_t cap = 0, len = 0;
  bool put(const void *p, size_t n) {
    if (len + n > cap) return false;
    memcpy(buf + len, p, n);
    len += n;
    return true;
  }
  bool put(const String &s) { return put(s.c_str(), s.length()); }
};

String partHeader(const char *name, const char *filename = nullptr, const char *type = nullptr) {
  String h = String("--") + BOUNDARY + "\r\nContent-Disposition: form-data; name=\"" + name + "\"";
  if (filename) h += String("; filename=\"") + filename + "\"";
  h += "\r\n";
  if (type) h += String("Content-Type: ") + type + "\r\n";
  return h + "\r\n";
}

String field(const char *name, const String &value) { return partHeader(name) + value + "\r\n"; }

String num(double v) {
  char b[32];
  snprintf(b, sizeof(b), "%.10g", v);
  return String(b);
}

void wavHeader(uint8_t *h, uint32_t dataSize, uint32_t rate) {
  const uint32_t chunk = 36 + dataSize, sub1 = 16, byteRate = rate * 2;
  const uint16_t fmt = 1, ch = 1, align = 2, bits = 16;
  memcpy(h, "RIFF", 4); memcpy(h + 4, &chunk, 4); memcpy(h + 8, "WAVEfmt ", 8);
  memcpy(h + 16, &sub1, 4); memcpy(h + 20, &fmt, 2); memcpy(h + 22, &ch, 2); memcpy(h + 24, &rate, 4);
  memcpy(h + 28, &byteRate, 4); memcpy(h + 32, &align, 2); memcpy(h + 34, &bits, 2);
  memcpy(h + 36, "data", 4); memcpy(h + 40, &dataSize, 4);
}

}  // namespace

GatewayResult postEdgeCycle(const VoiceFeatures &f, const VoiceScore &s, const EdgeImage *image,
                            const int16_t *pcm, size_t pcmCount, const EdgeImage *idImage) {
  GatewayResult result;
  static String verdictBuf, riskBuf;  // kept alive after return, per gateway.h
  if (!WiFi.isConnected()) return result;

  String voiceJson;
  if (f.ok) {
    voiceJson = String("{\"high_frequency_ratio\":") + num(f.hfRatio) + ",\"spectral_centroid_std\":" +
                num(f.centroidStd) + ",\"energy_variance\":" + num(f.energyVariance) + ",\"rms\":" + num(f.rms) +
                ",\"device_liveness_score\":" + (s.speech ? num(s.liveness) : String("null")) + "}";
  }
  size_t cap = 2048 + voiceJson.length() + (image ? image->len : 0) + (idImage ? idImage->len : 0);
#ifdef EDGE_SEND_RAW_AUDIO
  cap += 44 + pcmCount * sizeof(int16_t);
#endif
  Body body;
  body.cap = cap;
  body.buf = (uint8_t *)heap_caps_malloc(cap, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!body.buf) {
    Serial.println("[gateway] body allocation failed");
    return result;
  }
  bool ok = true;
  if (f.ok) ok &= body.put(field("voice_features", voiceJson));
#ifdef EDGE_SEND_RAW_AUDIO
  if (pcm && pcmCount) {
    uint8_t h[44];
    wavHeader(h, pcmCount * sizeof(int16_t), SAMPLE_RATE);
    ok &= body.put(partHeader("voice_audio", "voice.wav", "audio/wav")) && body.put(h, 44) &&
          body.put(pcm, pcmCount * sizeof(int16_t)) && body.put(String("\r\n"));
  }
#endif
  if (image && image->jpg && image->len) {
    ok &= body.put(partHeader("image", "capture.jpg", "image/jpeg")) && body.put(image->jpg, image->len) &&
          body.put(String("\r\n")) && body.put(field("kind", image->kind)) &&
          body.put(field("sharpness", num(image->sharpness))) && body.put(field("brightness", num(image->brightness)));
  }
  if (idImage && idImage->jpg && idImage->len) {
    ok &= body.put(partHeader("id_document", "id.jpg", "image/jpeg")) && body.put(idImage->jpg, idImage->len) &&
          body.put(String("\r\n"));
  }
  ok &= body.put(String("--") + BOUNDARY + "--\r\n");
  if (!ok) {
    Serial.println("[gateway] body overflow");
    free(body.buf);
    return result;
  }

  // Same patience as api.cpp: one retry with long timeouts recovers marginal Wi-Fi.
  int code = -1;
  for (int attempt = 0; attempt < 2 && code != 200; attempt++) {
    if (attempt) delay(500);
    HTTPClient http;
    http.begin(String(GATEWAY_URL) + "/edge/cycle");
    http.addHeader("Content-Type", String("multipart/form-data; boundary=") + BOUNDARY);
    http.addHeader("X-Device-Token", DEVICE_TOKEN);
    http.setConnectTimeout(15000);
    http.setTimeout(20000);
    code = http.POST(body.buf, body.len);
    if (code == 200) {
      JsonDocument doc;
      if (!deserializeJson(doc, http.getString()) && !doc["verdict"].isNull()) {
        noteScenario(doc);
        verdictBuf = doc["verdict"].as<const char *>();
        riskBuf = doc["risk_level"].isNull() ? "" : doc["risk_level"].as<const char *>();
        result.ok = true;
        result.verdict = verdictBuf.c_str();
        result.riskLevel = riskBuf.c_str();
      } else {
        Serial.println("[gateway] answer missing verdict");
      }
    } else {
      Serial.printf("[gateway] /edge/cycle: HTTP %d\n", code);
    }
    http.end();
  }
  free(body.buf);
  return result;
}

bool pingGateway() {
  if (!WiFi.isConnected()) return false;
  HTTPClient http;
  http.begin(String(GATEWAY_URL) + "/edge/ping");
  http.addHeader("X-Device-Token", DEVICE_TOKEN);
  http.setTimeout(5000);
  const int code = http.GET();
  if (code == 200) {
    JsonDocument doc;
    if (!deserializeJson(doc, http.getString())) noteScenario(doc);
  }
  http.end();
  return code == 200;
}

#endif  // USE_GATEWAY
