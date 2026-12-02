#ifdef ENABLE_CAMERA

#include "camera.h"

#include <Arduino.h>
#include <esp_camera.h>
#include "config.h"
#include <esp_heap_caps.h>
#include <img_converters.h>

// Exposure bias, -2 (darkest) .. +2. Set in config.h to override; see initCamera().
#ifndef CAMERA_AE_LEVEL
#define CAMERA_AE_LEVEL -2
#endif

// XIAO ESP32-S3 Sense camera connector pinout (Seeed's CAMERA_MODEL_XIAO_ESP32S3).
// No conflict with the PDM mic (GPIO 41/42) or the user LED (GPIO 21).
#define CAM_PIN_PWDN  -1
#define CAM_PIN_RESET -1
#define CAM_PIN_XCLK  10
#define CAM_PIN_SIOD  40
#define CAM_PIN_SIOC  39
#define CAM_PIN_D7    48
#define CAM_PIN_D6    11
#define CAM_PIN_D5    12
#define CAM_PIN_D4    14
#define CAM_PIN_D3    16
#define CAM_PIN_D2    18
#define CAM_PIN_D1    17
#define CAM_PIN_D0    15
#define CAM_PIN_VSYNC 38
#define CAM_PIN_HREF  47
#define CAM_PIN_PCLK  13

static camera_fb_t *currentFrame = nullptr;

bool initCamera() {
  camera_config_t config = {};
  config.pin_pwdn = CAM_PIN_PWDN;
  config.pin_reset = CAM_PIN_RESET;
  config.pin_xclk = CAM_PIN_XCLK;
  config.pin_sccb_sda = CAM_PIN_SIOD;
  config.pin_sccb_scl = CAM_PIN_SIOC;
  config.pin_d7 = CAM_PIN_D7;
  config.pin_d6 = CAM_PIN_D6;
  config.pin_d5 = CAM_PIN_D5;
  config.pin_d4 = CAM_PIN_D4;
  config.pin_d3 = CAM_PIN_D3;
  config.pin_d2 = CAM_PIN_D2;
  config.pin_d1 = CAM_PIN_D1;
  config.pin_d0 = CAM_PIN_D0;
  config.pin_vsync = CAM_PIN_VSYNC;
  config.pin_href = CAM_PIN_HREF;
  config.pin_pclk = CAM_PIN_PCLK;
  config.xclk_freq_hz = 20000000;
  config.ledc_timer = LEDC_TIMER_0;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.pixel_format = PIXFORMAT_JPEG;
  // VGA keeps uploads ~30–60 KB: enough for face detection and ELA, small
  // enough to survive the marginal Wi-Fi links seen in testing.
  config.frame_size = FRAMESIZE_VGA;
  config.jpeg_quality = 12;  // 0–63, lower = better quality
  config.fb_count = 1;
  config.fb_location = CAMERA_FB_IN_PSRAM;
  config.grab_mode = CAMERA_GRAB_LATEST;  // always the newest frame, not a stale queued one

  Serial.println("[camera] esp_camera_init()...");
  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("[camera] init failed: 0x%x (is the Sense expansion board attached?)\n", err);
    return false;
  }

  // The OV3660's frames come out upside down with oversaturated colour (the
  // same correction Espressif's CameraWebServer example applies). Upside-down
  // faces are invisible to the backend's Haar face gate, so this matters.
  sensor_t *s = esp_camera_sensor_get();
  if (s && s->id.PID == OV3660_PID) {
    s->set_vflip(s, 1);
    s->set_saturation(s, -2);
  }
  // Highlight-protecting exposure (2 Dec): looking at a lit laptop screen in a dark
  // room, auto-exposure metered for the room and burned 33–58% of the screen to pure
  // white, so no face could be found and no software step could recover it. Like a
  // webcam, bias exposure down, keep night mode (longer exposure) off and cap the
  // sensor gain; a dark room then stays dark instead of the screen blowing out.
  if (s) {
    s->set_brightness(s, 0);
    s->set_exposure_ctrl(s, 1);   // auto exposure on
    s->set_aec2(s, 0);            // no night mode
    s->set_ae_level(s, CAMERA_AE_LEVEL);
    s->set_gain_ctrl(s, 1);       // auto gain on, but capped
    s->set_gainceiling(s, GAINCEILING_4X);
  }

  // The first frames after init are often under-exposed while auto-exposure
  // settles; grab and drop a few.
  for (int i = 0; i < 3; i++) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (fb) esp_camera_fb_return(fb);
    delay(100);
  }
  sensor_t *sensor = esp_camera_sensor_get();
  Serial.printf("[camera] ready (VGA JPEG), sensor PID 0x%x, highlight-priority auto exposure (build 2 Dec)\n",
                sensor ? sensor->id.PID : 0);
  return true;
}

// ---- Highlight-priority auto exposure (2 Dec) ------------------------------------
// The sensor's own auto exposure meters the whole scene. Facing a lit laptop screen in
// a dark room it exposes for the room and burns the screen (and the face on it) to
// white — 15–58% of screen pixels were saturated, which no later processing can undo.
// Like a webcam's highlight-priority metering: after each photo, measure a 1/8-scale
// copy; if more than AE_MAX_SAT_FRAC of it is burned, switch to manual exposure,
// shorten it and retake; if highlights end up too dark, lengthen it again (and hand
// back to the sensor's auto exposure at the maximum). The exposure is kept across
// cycles, so it converges over a cycle or two and then needs no retakes.
#define AE_MAX_TRIES 5
#define AE_SAT_LEVEL 245          // luma at/above this counts as burned
#define AE_MAX_SAT_FRAC 0.02f     // at most 2% of the centre burned (metered: centre half, not lamps at the edges)
#define AE_MIN_P95 140            // brightest 5% must stay at least this bright
#define AE_START 300              // first manual exposure (driver range 0-1200)

static uint8_t *meterBuf = nullptr;
static size_t meterBufLen = 0;
static bool manualExposure = false;
static int aecValue = AE_START;

struct Meter {
  bool ok = false;
  float satFrac = 0.0f;
  int p95 = 0;
};

static Meter meterFrame(const camera_fb_t *fb) {
  Meter m;
  const int w = fb->width / 8, h = fb->height / 8;
  const size_t need = (size_t)w * h * 2;
  if (need > meterBufLen) {
    free(meterBuf);
    meterBuf = (uint8_t *)heap_caps_malloc(need, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    meterBufLen = meterBuf ? need : 0;
  }
  if (!meterBuf || !jpg2rgb565(fb->buf, fb->len, meterBuf, JPG_SCALE_8X)) return m;
  // Centre-weighted: only the central half of the picture (where the wearer looks: the
  // screen, the person) is metered, so a lamp or window at the edge can't drag exposure.
  uint32_t hist[256] = {0};
  int n = 0;
  for (int y = h / 4; y < 3 * h / 4; y++) {
    for (int x = w / 4; x < 3 * w / 4; x++) {
      const int i = y * w + x;
      const uint16_t v = (uint16_t)(meterBuf[2 * i] << 8) | meterBuf[2 * i + 1];  // RGB565, high byte first
      const int r = ((v >> 11) & 0x1F) * 255 / 31, g = ((v >> 5) & 0x3F) * 255 / 63, b = (v & 0x1F) * 255 / 31;
      hist[(77 * r + 150 * g + 29 * b) >> 8]++;
      n++;
    }
  }
  if (n == 0) return m;
  uint32_t sat = 0, cum = 0;
  for (int y = AE_SAT_LEVEL; y < 256; y++) sat += hist[y];
  for (int y = 255; y >= 0; y--) {
    cum += hist[y];
    if (cum >= (uint32_t)(n / 20)) { m.p95 = y; break; }
  }
  m.satFrac = (float)sat / n;
  m.ok = true;
  return m;
}

static void applyExposure(sensor_t *s) {
  if (manualExposure) {
    s->set_exposure_ctrl(s, 0);
    s->set_gain_ctrl(s, 0);
    s->set_agc_gain(s, 0);
    s->set_aec_value(s, aecValue);
  } else {
    s->set_exposure_ctrl(s, 1);
    s->set_gain_ctrl(s, 1);
  }
  camera_fb_t *stale = esp_camera_fb_get();  // the frame in flight still has the old exposure
  if (stale) esp_camera_fb_return(stale);
}

bool captureJpeg(const uint8_t **jpg, size_t *len) {
  releaseFrame();
  sensor_t *s = esp_camera_sensor_get();
  Meter m;
  int tries = 0;
  for (; tries < AE_MAX_TRIES; tries++) {
    currentFrame = esp_camera_fb_get();
    if (!currentFrame) break;
    m = meterFrame(currentFrame);
    if (!m.ok || !s) break;
    const bool burned = m.satFrac > AE_MAX_SAT_FRAC;
    const bool tooDark = manualExposure && m.p95 < AE_MIN_P95;
    if ((!burned && !tooDark) || tries == AE_MAX_TRIES - 1) break;
    esp_camera_fb_return(currentFrame);
    currentFrame = nullptr;
    if (burned) {
      if (!manualExposure) manualExposure = true;            // keep aecValue from earlier cycles
      else aecValue = max(4, aecValue * 6 / 10);
    } else {
      aecValue = aecValue * 14 / 10;
      if (aecValue >= 1200) { manualExposure = false; aecValue = AE_START; }  // dark scene: sensor AE again
    }
    applyExposure(s);
  }
  if (!currentFrame) {
    Serial.println("[camera] capture failed");
    return false;
  }
  if (m.ok)
    Serial.printf("[camera] exposure %s%s, centre burned %.1f%%, p95 %d, retakes %d\n",
                  manualExposure ? "manual aec=" : "auto", manualExposure ? String(aecValue).c_str() : "",
                  100.0f * m.satFrac, m.p95, tries);
  else
    Serial.printf("[camera] metering failed (%s) - photo sent with the sensor's own exposure\n",
                  !s ? "no sensor handle" : (!meterBuf ? "no memory for the metering image" : "JPEG decode failed"));
  *jpg = currentFrame->buf;
  *len = currentFrame->len;
  return true;
}

void releaseFrame() {
  if (currentFrame) {
    esp_camera_fb_return(currentFrame);
    currentFrame = nullptr;
  }
}

#endif  // ENABLE_CAMERA
