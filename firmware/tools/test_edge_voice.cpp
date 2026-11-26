// PC check of the on-device voice pipeline: prints features + score per WAV so
// firmware/tools/check_edge_voice.py can compare them with the server's Python.
// Build: g++ -O2 -std=c++17 -Ifirmware/include firmware/tools/test_edge_voice.cpp firmware/src/edge_voice.cpp -o edge_voice_test
#include <cstdio>
#include <cstdint>
#include <vector>

#include "edge_voice.h"

static bool readWav(const char *path, std::vector<int16_t> &out) {
  FILE *fp = fopen(path, "rb");
  if (!fp) return false;
  unsigned char hdr[44];
  if (fread(hdr, 1, 44, fp) != 44) { fclose(fp); return false; }  // canonical 44-byte PCM header
  int16_t buf[4096];
  size_t got;
  while ((got = fread(buf, sizeof(int16_t), 4096, fp)) > 0) out.insert(out.end(), buf, buf + got);
  fclose(fp);
  return true;
}

int main(int argc, char **argv) {
  for (int i = 1; i < argc; i++) {
    std::vector<int16_t> pcm;
    if (!readWav(argv[i], pcm)) { printf("%s,ERROR\n", argv[i]); continue; }
    VoiceFeatures f = extractVoiceFeatures(pcm.data(), pcm.size());
    VoiceScore s = classifyVoice(f);
    printf("%s,%.12g,%.12g,%.12g,%.12g,%d,%.12g\n", argv[i], f.hfRatio, f.centroidStd, f.energyVariance, f.rms,
           s.speech, s.speech ? s.liveness : -1.0);
  }
  return 0;
}
