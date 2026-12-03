// Real-Time Fraud Detection Smart Glasses.
//
// Default build (env seeed_xiao_esp32s3) — voice only:
//   connect Wi-Fi -> init PDM mic -> loop { record 5s -> POST /voice-check
//   -> POST /risk-score with voice_liveness_score only -> LED verdict }.
//
// glasses_camera build (-DENABLE_CAMERA) adds, each cycle after the voice
// check: capture one JPEG -> POST /face-check (video-call scenario), or
// /document-check while the BOOT button is held (in-person ID scenario) ->
// that score joins voice in the same /risk-score call.
//
// glasses_gateway build (-DENABLE_CAMERA -DUSE_GATEWAY) is the final pipeline:
// each cycle the glasses compute the voice features and run the voice classifier
// on-device (TinyML, edge_voice.cpp), check the photo's sharpness/brightness
// (edge_image.cpp) and send features + score + usable photo to the phone gateway
// (POST /edge/cycle). The gateway runs the server checks and fusion and answers
// with the verdict; if it can't be reached, the glasses show their own on-device
// voice verdict. No audio leaves the glasses in this build (unless
// EDGE_SEND_RAW_AUDIO is set for test-set collection).

#include <Arduino.h>
#include <WiFi.h>

#include <cmath>
#include <cstring>
#include <esp_heap_caps.h>

#include "api.h"
#include "config.h"
#include "microphone.h"
#include "wifi_manager.h"

#ifdef USE_GATEWAY
#include "edge_voice.h"
#include "gateway.h"
#ifdef ENABLE_CAMERA
#include "edge_image.h"
#endif
#endif

#ifdef ENABLE_CAMERA
#include "camera.h"

// XIAO's BOOT button (GPIO 0, active low) is free once booted: hold it while
// the photo is taken to check a document instead of a face.
#define MODE_BUTTON_PIN 0
#define ID_CUE_MS 3000  // in person: steady LED while the wearer holds up the ID card

// Set by the camera init task. esp_camera_init() was seen to hang forever on
// this board's OV3660 sensor in August (SCCB probe never returned), so init
// runs once in its own task: if it hangs, only that task is stuck and the
// voice loop carries on without the camera. Never retried from loop().
static volatile bool camReady = false;

static void cameraInitTask(void *) {
  camReady = initCamera();
  if (!camReady) Serial.println("[camera] init failed — continuing voice-only");
  vTaskDelete(nullptr);
}

// Photographs whatever the wearer faces and fills in the matching score.
static void cameraCheck(RiskInputs &inputs) {
  if (!camReady) {
    Serial.println("[loop] camera not ready (init failed or still hanging) — voice only this cycle");
    return;
  }
  const bool docMode = digitalRead(MODE_BUTTON_PIN) == LOW;
  const uint8_t *jpg = nullptr;
  size_t len = 0;
  if (!captureJpeg(&jpg, &len)) return;
  Serial.printf("[loop] captured %u-byte JPEG (%s mode)\n", (unsigned)len, docMode ? "document" : "face");

  if (docMode) {
    ImageCheckResult r = postImageCheck("/document-check", "document", "doc_authenticity_score", jpg, len);
    if (r.ok) {
      inputs.docAuthenticityScore = r.score;
      Serial.printf("[loop] doc_authenticity_score=%.2f\n", r.score);
    }
  } else {
    ImageCheckResult r = postImageCheck("/face-check", "image", "face_liveness_score", jpg, len);
    if (r.ok) {
      inputs.faceLivenessScore = r.score;
      Serial.printf("[loop] face_liveness_score=%.2f\n", r.score);
    }
  }
  releaseFrame();  // the frame never outlives this cycle
}
#endif

static void blinkLed(int times, int onMs, int offMs) {
  for (int i = 0; i < times; i++) {
    digitalWrite(ALERT_LED_PIN, HIGH);
    delay(onMs);
    digitalWrite(ALERT_LED_PIN, LOW);
    if (i < times - 1) delay(offMs);
  }
}

// Single onboard LED, so severity is encoded as blink count/speed rather
// than color: SAFE / TRUSTED = one slow blink, SUSPICIOUS / NEEDS_SECONDARY_VERIFICATION
// = three medium blinks, FRAUD / HIGH_RISK_IMPERSONATION = five fast blinks.
// Accepts both the old risk levels and the new verdicts.
static void showVerdict(const char *level) {
  if (strcmp(level, "SAFE") == 0 || strcmp(level, "TRUSTED") == 0) {
    blinkLed(1, 600, 0);
  } else if (strcmp(level, "SUSPICIOUS") == 0 || strcmp(level, "NEEDS_SECONDARY_VERIFICATION") == 0) {
    blinkLed(3, 250, 200);
  } else if (strcmp(level, "FRAUD") == 0 || strcmp(level, "HIGH_RISK_IMPERSONATION") == 0) {
    blinkLed(5, 100, 100);
  } else {
    // Unrecognized/empty risk level — distinct pattern so it's visibly
    // different from a real verdict, not silently treated as SAFE.
    blinkLed(2, 800, 400);
  }
}

#ifdef USE_GATEWAY
// Offline: one long "no network" blink, then the on-device voice verdict using the
// same bands as fusion (>= 0.65 trusted, >= 0.35 secondary, else high risk).
static void showOfflineVoice(const VoiceScore &s) {
  blinkLed(1, 1500, 0);
  delay(500);
  if (!s.speech) showVerdict("");
  else if (s.liveness >= 0.65) showVerdict("TRUSTED");
  else if (s.liveness >= 0.35) showVerdict("NEEDS_SECONDARY_VERIFICATION");
  else showVerdict("HIGH_RISK_IMPERSONATION");
}

static void gatewayCycle(const int16_t *samples, size_t count) {
  const uint32_t t0 = millis();
  const VoiceFeatures f = extractVoiceFeatures(samples, count);
  const VoiceScore s = classifyVoice(f);
  Serial.printf("[edge] voice features in %lu ms: hf=%.6g centroid_std=%.6g energy_var=%.6g rms=%.4f\n",
                (unsigned long)(millis() - t0), f.hfRatio, f.centroidStd, f.energyVariance, f.rms);
  if (s.speech) Serial.printf("[edge] on-device voice liveness=%.4f\n", s.liveness);
  else Serial.println("[edge] no speech in this clip — voice not scored");

  EdgeImage image, idImage;
  bool haveImage = false, haveId = false;
  uint8_t *faceCopy = nullptr;  // in person: the face is copied out before the camera takes the ID
#ifdef ENABLE_CAMERA
  pingGateway();  // refreshes the scenario chosen in the wearer app
  const bool inPerson = camReady && gatewayInPerson();
  if (camReady) {
    const bool docMode = !inPerson && digitalRead(MODE_BUTTON_PIN) == LOW;
    if (captureJpeg(&image.jpg, &image.len)) {
      const uint32_t t1 = millis();
      const ImageQuality q = assessImage(image.jpg, image.len);
      Serial.printf("[edge] %s %u B, quality in %lu ms: sharpness=%.1f brightness=%.1f -> %s\n",
                    inPerson ? "face" : "image", (unsigned)image.len, (unsigned long)(millis() - t1), q.sharpness,
                    q.brightness, q.usable ? "send" : "skip");
      if (q.usable) {
        image.kind = docMode ? "document" : "face";
        image.sharpness = q.sharpness;
        image.brightness = q.brightness;
        haveImage = true;
      }
    }
    if (inPerson) {
      // In person: the face first, then the ID card in the same cycle, so the document check
      // and face-to-ID compare credentials presented in this interaction only. The face is
      // copied to PSRAM (the camera has one frame buffer) and freed at the end of the cycle.
      if (haveImage) {
        faceCopy = (uint8_t *)heap_caps_malloc(image.len, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
        if (faceCopy) {
          memcpy(faceCopy, image.jpg, image.len);
          image.jpg = faceCopy;
        } else {
          haveImage = false;
        }
      }
      releaseFrame();
      Serial.printf("[edge] in person: hold the ID card in front of the glasses (LED on, %d ms)\n", ID_CUE_MS);
      digitalWrite(ALERT_LED_PIN, HIGH);  // steady light = show the ID now
      delay(ID_CUE_MS);
      digitalWrite(ALERT_LED_PIN, LOW);
      if (captureJpeg(&idImage.jpg, &idImage.len)) {
        const ImageQuality q = assessImage(idImage.jpg, idImage.len);
        Serial.printf("[edge] ID %u B: sharpness=%.1f brightness=%.1f -> %s\n", (unsigned)idImage.len, q.sharpness,
                      q.brightness, q.usable ? "send" : "skip");
        if (q.usable) {
          idImage.kind = "document";
          haveId = true;
        }
      }
    }
  }
#endif
#if defined(ENABLE_CAMERA) && !defined(IN_PERSON_SEND_VOICE)
  // In person the visitor is physically present and the threat is a forged ID, so the checks
  // are the ID and the face match; the voice is not sent (define IN_PERSON_SEND_VOICE to send it).
  VoiceFeatures sendF = f;
  if (inPerson) sendF.ok = false;
#else
  const VoiceFeatures &sendF = f;
#endif
  const GatewayResult r = postEdgeCycle(sendF, s, haveImage ? &image : nullptr, samples, count,
                                        haveId ? &idImage : nullptr);
#ifdef ENABLE_CAMERA
  releaseFrame();  // the frame never outlives this cycle
  if (faceCopy) free(faceCopy);
#endif
  Serial.printf("[edge] cycle took %lu ms\n", (unsigned long)(millis() - t0));
  if (r.ok) {
    Serial.printf("[edge] verdict=%s risk_level=%s\n", r.verdict, r.riskLevel);
    showVerdict(r.verdict);
  } else {
    Serial.println("[edge] gateway unreachable — showing on-device voice verdict");
    showOfflineVoice(s);
  }
}
#endif

#ifdef HW_TEST
// One-off end-to-end test of the assembled glasses (env glasses_hwtest): one 60 s
// recording -> /voice-check, then 6 photos 10 s apart -> /face-check, then one
// /risk-score verdict on the LED. Runs once, then idles. Times every step, so the
// serial log doubles as a first latency measurement on the real hardware.
#define HW_TEST_VOICE_SECONDS 10
#define HW_TEST_PHOTOS 0
#define HW_TEST_PHOTO_PERIOD_MS 10000
static bool hwTestDone = false;

static void hardwareTest() {
  Serial.println("\n[hwtest] ===== hardware test: 60 s voice + 6 photos =====");
  const unsigned long camWaitStart = millis();
  while (!camReady && millis() - camWaitStart < 15000) delay(100);
  Serial.printf("[hwtest] camera %s\n", camReady ? "ready" : "NOT ready (photos will be skipped)");
  Serial.printf("[hwtest] Wi-Fi RSSI now: %d dBm\n", WiFi.RSSI());

  // ---- voice ----
  blinkLed(3, 150, 150);  // three quick blinks = start talking
  Serial.printf("[hwtest] RECORDING %d s — speak now\n", HW_TEST_VOICE_SECONDS);
  unsigned long t0 = millis();
  size_t n = 0;
  int16_t *samples = recordSeconds(HW_TEST_VOICE_SECONDS, &n);
  Serial.printf("[hwtest] recorded %u samples in %lu ms\n", (unsigned)n, millis() - t0);
  RiskInputs inputs;
  if (samples && n) {
    t0 = millis();
    VoiceCheckResult v = postVoiceCheck(samples, n, SAMPLE_RATE);
    Serial.printf("[hwtest] /voice-check: %s in %lu ms", v.ok ? "ok" : "FAILED", millis() - t0);
    if (v.ok) {
      Serial.printf(", voice_liveness_score=%.2f\n", v.voiceLivenessScore);
      inputs.voiceLivenessScore = v.voiceLivenessScore;
    } else {
      Serial.println(" (no score: upload failed or no speech detected)");
    }
  }
  if (samples) free(samples);

  // ---- photos ----
  for (int i = 0; i < HW_TEST_PHOTOS && camReady; i++) {
    const unsigned long shot = millis();
    blinkLed(1, 100, 0);  // one short blink = photo now
    const uint8_t *jpg = nullptr;
    size_t len = 0;
    if (captureJpeg(&jpg, &len)) {
      t0 = millis();
      ImageCheckResult r = postImageCheck("/face-check", "image", "face_liveness_score", jpg, len);
      Serial.printf("[hwtest] photo %d/%d: %u bytes, /face-check %s in %lu ms", i + 1, HW_TEST_PHOTOS,
                    (unsigned)len, r.ok ? "ok" : "no score (no face found, or upload failed)", millis() - t0);
      if (r.ok) {
        Serial.printf(", face_liveness_score=%.2f", r.score);
        inputs.faceLivenessScore = r.score;  // last face score goes into the verdict
      }
      Serial.println();
      releaseFrame();
    } else {
      Serial.printf("[hwtest] photo %d/%d: capture FAILED\n", i + 1, HW_TEST_PHOTOS);
    }
    const unsigned long spent = millis() - shot;
    if (i < HW_TEST_PHOTOS - 1 && spent < HW_TEST_PHOTO_PERIOD_MS) delay(HW_TEST_PHOTO_PERIOD_MS - spent);
  }

  // ---- verdict ----
  t0 = millis();
  RiskScoreResult risk = postRiskScore(inputs);
  if (risk.ok) {
    Serial.printf("[hwtest] /risk-score in %lu ms: fraud_risk_score=%.2f risk_level=%s\n", millis() - t0,
                  risk.fraudRiskScore, risk.riskLevel);
    showVerdict(risk.riskLevel);
  } else {
    Serial.println("[hwtest] /risk-score FAILED");
  }
  Serial.println("[hwtest] ===== done — press RESET to run again =====");
}
#endif

static bool micReady = false;

void setup() {
  Serial.begin(115200);
  delay(1500); // let native USB CDC settle before the first prints
  Serial.println("\n[boot] Real-Time Fraud Detection Smart Glasses — voice module");

  pinMode(ALERT_LED_PIN, OUTPUT);
  digitalWrite(ALERT_LED_PIN, LOW);

  Serial.printf("[boot] PSRAM found: %s, size: %u bytes\n", psramFound() ? "yes" : "no", ESP.getPsramSize());

  // Boot diagnostic: reports the configured network's RSSI (weak signal was
  // the main cause of upload failures in testing) and encryption type, so a
  // wrong password can be told apart from an auth type WiFi.begin(ssid,
  // password) can't do at all (e.g. WPA2-Enterprise, which needs a username).
  Serial.println("[boot] scanning for WIFI_SSID...");
  int n = WiFi.scanNetworks();
  for (int i = 0; i < n; i++) {
    if (WiFi.SSID(i) == String(WIFI_SSID)) {
      wifi_auth_mode_t enc = WiFi.encryptionType(i);
      const char *encName = "unknown";
      switch (enc) {
        case WIFI_AUTH_OPEN: encName = "OPEN"; break;
        case WIFI_AUTH_WEP: encName = "WEP"; break;
        case WIFI_AUTH_WPA_PSK: encName = "WPA_PSK"; break;
        case WIFI_AUTH_WPA2_PSK: encName = "WPA2_PSK"; break;
        case WIFI_AUTH_WPA_WPA2_PSK: encName = "WPA_WPA2_PSK"; break;
        case WIFI_AUTH_WPA2_ENTERPRISE: encName = "WPA2_ENTERPRISE (needs username, not just password!)"; break;
        case WIFI_AUTH_WPA3_PSK: encName = "WPA3_PSK"; break;
        default: break;
      }
      Serial.printf("[boot] found %s: RSSI=%d encryption=%s\n", WIFI_SSID, WiFi.RSSI(i), encName);
    }
  }
  if (n == 0) Serial.println("[boot] scan found no networks at all");

  if (!connectWifi()) {
    Serial.println("[boot] Wi-Fi connect failed — will retry each cycle");
  }

  micReady = initMicrophone();
  if (!micReady) {
    Serial.println("[boot] Microphone init failed — voice checks will be skipped");
  }

#ifdef ENABLE_CAMERA
  pinMode(MODE_BUTTON_PIN, INPUT_PULLUP);
  Serial.println("[boot] starting camera init in background...");
  xTaskCreate(cameraInitTask, "cam_init", 8192, nullptr, 1, nullptr);
#endif
}

void loop() {
  if (!isWifiConnected()) {
    Serial.println("[loop] Wi-Fi not connected, retrying...");
    connectWifi();
    delay(LOOP_INTERVAL_MS);
    return;
  }

  if (!micReady) {
    Serial.println("[loop] Microphone not ready, retrying init...");
    micReady = initMicrophone();
    delay(LOOP_INTERVAL_MS);
    return;
  }

#ifdef HW_TEST
  if (!hwTestDone) {
    hardwareTest();
    hwTestDone = true;
  }
  delay(1000);
  return;
#endif

  Serial.println("[loop] recording...");
  size_t sampleCount = 0;
  int16_t *samples = recordToBuffer(&sampleCount);
  if (!samples || sampleCount == 0) {
    Serial.println("[loop] recording failed, skipping cycle");
    if (samples) free(samples);
    delay(LOOP_INTERVAL_MS);
    return;
  }
  Serial.printf("[loop] captured %u samples\n", (unsigned)sampleCount);

#ifdef USE_GATEWAY
  gatewayCycle(samples, sampleCount);
  free(samples);
  delay(LOOP_INTERVAL_MS);
  return;
#endif

  VoiceCheckResult voiceRes = postVoiceCheck(samples, sampleCount, SAMPLE_RATE);
  free(samples);

  RiskInputs inputs;
  if (voiceRes.ok) {
    Serial.printf("[loop] voice_liveness_score=%.2f spoof_detected=%s\n",
                  voiceRes.voiceLivenessScore, voiceRes.spoofDetected ? "true" : "false");
    inputs.voiceLivenessScore = voiceRes.voiceLivenessScore;
  } else {
    // No speech (or upload failed): voice is left out of this cycle's verdict, but the
    // camera check still runs — silent scenes (in-person ID checks) need their photo.
    Serial.println("[loop] no voice score this cycle (no speech or upload failed) — continuing with the camera");
#ifndef ENABLE_CAMERA
    delay(LOOP_INTERVAL_MS);
    return;
#endif
  }
#ifdef ENABLE_CAMERA
  cameraCheck(inputs);
#endif

  if (std::isnan(inputs.voiceLivenessScore) && std::isnan(inputs.faceLivenessScore) &&
      std::isnan(inputs.docAuthenticityScore)) {
    // Nothing was evaluated (no speech, no usable photo): an empty /risk-score body is
    // rejected (HTTP 422), so skip the call and keep the previous LED state.
    Serial.println("[loop] nothing evaluated this cycle, no verdict");
    delay(LOOP_INTERVAL_MS);
    return;
  }

  RiskScoreResult riskRes = postRiskScore(inputs);
  if (!riskRes.ok) {
    Serial.println("[loop] /risk-score failed, skipping verdict display");
    delay(LOOP_INTERVAL_MS);
    return;
  }
  Serial.printf("[loop] fraud_risk_score=%.2f risk_level=%s\n", riskRes.fraudRiskScore, riskRes.riskLevel);

  showVerdict(riskRes.riskLevel);

  delay(LOOP_INTERVAL_MS);
}
