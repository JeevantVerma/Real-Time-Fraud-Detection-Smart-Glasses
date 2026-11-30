#include "microphone.h"
#include "config.h"

#include <Arduino.h>
#include <driver/i2s_pdm.h>
#include <esp_heap_caps.h>

static i2s_chan_handle_t rx_handle = nullptr;

bool initMicrophone() {
  i2s_chan_config_t chan_cfg = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_AUTO, I2S_ROLE_MASTER);
  if (i2s_new_channel(&chan_cfg, nullptr, &rx_handle) != ESP_OK) {
    Serial.println("[mic] i2s_new_channel failed");
    return false;
  }

  i2s_pdm_rx_config_t pdm_rx_cfg = {
    .clk_cfg = I2S_PDM_RX_CLK_DEFAULT_CONFIG(SAMPLE_RATE),
    .slot_cfg = I2S_PDM_RX_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO),
    .gpio_cfg = {
      .clk = MIC_CLK_PIN,
      .din = MIC_DATA_PIN,
      .invert_flags = {
        .clk_inv = false,
      },
    },
  };

  if (i2s_channel_init_pdm_rx_mode(rx_handle, &pdm_rx_cfg) != ESP_OK) {
    Serial.println("[mic] i2s_channel_init_pdm_rx_mode failed");
    return false;
  }

  if (i2s_channel_enable(rx_handle) != ESP_OK) {
    Serial.println("[mic] i2s_channel_enable failed");
    return false;
  }

  Serial.println("[mic] initialized");
  return true;
}

int16_t *recordToBuffer(size_t *outSamples) {
  return recordSeconds(RECORD_SECONDS, outSamples);
}

int16_t *recordSeconds(size_t seconds, size_t *outSamples) {
  *outSamples = 0;

  const size_t numSamples = (size_t)SAMPLE_RATE * seconds;
  const size_t bufBytes = numSamples * sizeof(int16_t);

  // PSRAM-preferring allocation — a 5s 16kHz mono buffer is ~160KB, which
  // exceeds what's safe to take from internal SRAM (~270KB total, shared
  // with the rest of the app and the later HTTP body buffer). Confirmed
  // deterministic malloc failure with plain malloc() last phase.
  int16_t *buf = (int16_t *)heap_caps_malloc(bufBytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  if (!buf) {
    Serial.println("[mic] PSRAM allocation failed, falling back to SRAM");
    buf = (int16_t *)malloc(bufBytes);
  }
  if (!buf) {
    Serial.println("[mic] recordToBuffer: allocation failed entirely");
    return nullptr;
  }

  size_t totalRead = 0;
  uint8_t *writePtr = (uint8_t *)buf;
  while (totalRead < bufBytes) {
    size_t bytesRead = 0;
    esp_err_t err = i2s_channel_read(rx_handle, writePtr + totalRead, bufBytes - totalRead, &bytesRead, portMAX_DELAY);
    if (err != ESP_OK) {
      Serial.printf("[mic] i2s_channel_read failed: %d\n", err);
      break;
    }
    totalRead += bytesRead;
  }

  *outSamples = totalRead / sizeof(int16_t);
  conditionAudio(buf, *outSamples);
  return buf;
}

// Microphone front end, applied to every capture before it is used or sent.
// Measured on the assembled glasses (30 Nov): the PDM mic's raw output carries a
// DC offset and sub-100 Hz rumble that dominated the level, while the speech
// itself sat around 0.003-0.01 of full scale — below the server's speech gate
// (RMS 0.02), so genuine speech got no score. A one-pole DC/rumble blocker
// (~76 Hz) plus a fixed gain fixes both; the voice model's three features are
// level-invariant, so the gain only affects the speech gate, not the score.
#ifndef MIC_GAIN
#define MIC_GAIN 10.0f
#endif
void conditionAudio(int16_t *samples, size_t n) {
  if (!samples || n == 0) return;
  const float a = 0.97f;              // one-pole high-pass, ~76 Hz at 16 kHz
  float px = samples[0], py = 0.0f;   // start at the first sample: no start-up spike
  size_t clipped = 0;
  for (size_t i = 0; i < n; i++) {
    const float x = samples[i];
    py = a * (py + x - px);
    px = x;
    float v = py * MIC_GAIN;
    if (v > 32767.0f) { v = 32767.0f; clipped++; }
    if (v < -32768.0f) { v = -32768.0f; clipped++; }
    samples[i] = (int16_t)v;
  }
  if (clipped > n / 200) Serial.printf("[mic] %u samples clipped at gain %.0f — speaker too close/loud\n", (unsigned)clipped, (double)MIC_GAIN);
}
