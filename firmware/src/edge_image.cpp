#ifdef ENABLE_CAMERA

#include "edge_image.h"

#include <Arduino.h>
#include <esp_heap_caps.h>
#include <img_converters.h>

// VGA (640x480) decoded at 1/4 scale -> 160x120 RGB565.
static const int W = 160, H = 120;

ImageQuality assessImage(const uint8_t *jpg, size_t len) {
  ImageQuality q;
  uint8_t *rgb = (uint8_t *)heap_caps_malloc(W * H * 2, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  float *grey = (float *)heap_caps_malloc(W * H * sizeof(float), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!rgb || !grey || !jpg2rgb565(jpg, len, rgb, JPG_SCALE_4X)) {
    free(rgb);
    free(grey);
    return q;
  }
  double sum = 0.0;
  for (int i = 0; i < W * H; i++) {
    // esp32-camera writes RGB565 high byte first.
    const uint16_t v = (uint16_t)(rgb[2 * i] << 8) | rgb[2 * i + 1];
    const float r = ((v >> 11) & 0x1F) * (255.0f / 31.0f);
    const float g = ((v >> 5) & 0x3F) * (255.0f / 63.0f);
    const float b = (v & 0x1F) * (255.0f / 31.0f);
    grey[i] = 0.299f * r + 0.587f * g + 0.114f * b;
    sum += grey[i];
  }
  // 4-neighbour Laplacian over the interior; variance of the response.
  double lsum = 0.0, lsq = 0.0;
  int count = 0;
  for (int y = 1; y < H - 1; y++) {
    for (int x = 1; x < W - 1; x++) {
      const int i = y * W + x;
      const float l = grey[i - W] + grey[i + W] + grey[i - 1] + grey[i + 1] - 4.0f * grey[i];
      lsum += l;
      lsq += (double)l * l;
      count++;
    }
  }
  const double lmean = lsum / count;
  q.sharpness = (float)(lsq / count - lmean * lmean);
  q.brightness = (float)(sum / (W * H));
  q.ok = true;
  q.usable = q.sharpness >= EDGE_MIN_SHARPNESS && q.brightness >= EDGE_MIN_BRIGHTNESS &&
             q.brightness <= EDGE_MAX_BRIGHTNESS;
  free(rgb);
  free(grey);
  return q;
}

#endif  // ENABLE_CAMERA
