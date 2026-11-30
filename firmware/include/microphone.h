#ifndef MICROPHONE_H
#define MICROPHONE_H

#include <cstddef>
#include <cstdint>

// Initializes the onboard PDM microphone (XIAO ESP32-S3 Sense).
// Returns true on success.
bool initMicrophone();

// Blocks for RECORD_SECONDS, recording mono 16-bit PCM at SAMPLE_RATE into a
// PSRAM-backed buffer. Caller owns the returned buffer and must free() it.
// Returns nullptr on allocation or read failure; *outSamples is set to the
// number of int16_t samples actually captured.
int16_t *recordToBuffer(size_t *outSamples);

// Same, for an explicit duration (the hardware test records 60 s: ~1.9 MB in PSRAM).
int16_t *recordSeconds(size_t seconds, size_t *outSamples);

// Removes the mic's DC offset / sub-100 Hz rumble and applies MIC_GAIN (config.h,
// default 10) with saturation. Called by recordSeconds on every capture.
void conditionAudio(int16_t *samples, size_t n);

#endif
