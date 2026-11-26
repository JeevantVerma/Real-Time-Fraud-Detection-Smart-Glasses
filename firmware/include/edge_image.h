#ifndef EDGE_IMAGE_H
#define EDGE_IMAGE_H

#include <cstddef>
#include <cstdint>

// On-device visual feature extraction: sharpness (variance of the Laplacian) and
// brightness (mean grey level) of a frame, computed on a 1/4-scale decode of the
// JPEG. Frames that are too blurry or too dark/bright are skipped instead of
// uploaded. Thresholds start conservative and are tuned on own-device frames.

struct ImageQuality {
  bool ok = false;        // false: the JPEG could not be decoded
  float sharpness = 0;    // Laplacian variance on the small greyscale image
  float brightness = 0;   // mean grey level, 0..255
  bool usable = false;    // ok && within the thresholds below
};

#ifndef EDGE_MIN_SHARPNESS
#define EDGE_MIN_SHARPNESS 15.0f
#endif
#ifndef EDGE_MIN_BRIGHTNESS
#define EDGE_MIN_BRIGHTNESS 25.0f
#endif
#ifndef EDGE_MAX_BRIGHTNESS
#define EDGE_MAX_BRIGHTNESS 235.0f
#endif

ImageQuality assessImage(const uint8_t *jpg, size_t len);

#endif
