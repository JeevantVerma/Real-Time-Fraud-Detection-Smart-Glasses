#include "edge_voice.h"
#include "edge_params.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

#ifdef ARDUINO
#include <esp_heap_caps.h>
static void *edgeAlloc(size_t bytes) {
  void *p = heap_caps_malloc(bytes, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
  return p ? p : malloc(bytes);
}
#else
static void *edgeAlloc(size_t bytes) { return malloc(bytes); }
#endif

namespace {

// scipy.signal.lfilter, transposed direct form II, with initial state zi * x0.
void lfilterInPlace(double *x, size_t n, double x0) {
  double z[EDGE_HP_ORDER];
  for (int i = 0; i < EDGE_HP_ORDER; i++) z[i] = EDGE_HP_ZI[i] * x0;
  for (size_t i = 0; i < n; i++) {
    const double xi = x[i];
    const double yi = EDGE_HP_B[0] * xi + z[0];
    for (int k = 0; k < EDGE_HP_ORDER - 1; k++) z[k] = EDGE_HP_B[k + 1] * xi - EDGE_HP_A[k + 1] * yi + z[k + 1];
    z[EDGE_HP_ORDER - 1] = EDGE_HP_B[EDGE_HP_ORDER] * xi - EDGE_HP_A[EDGE_HP_ORDER] * yi;
    x[i] = yi;
  }
}

// In-place iterative radix-2 FFT on interleaved complex floats (re, im).
void fft(float *re, float *im, int n) {
  for (int i = 1, j = 0; i < n; i++) {
    int bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      float t = re[i]; re[i] = re[j]; re[j] = t;
      t = im[i]; im[i] = im[j]; im[j] = t;
    }
  }
  for (int len = 2; len <= n; len <<= 1) {
    const double ang = -2.0 * 3.14159265358979323846 / len;
    const float wr = (float)cos(ang), wi = (float)sin(ang);
    for (int i = 0; i < n; i += len) {
      float cr = 1.0f, ci = 0.0f;
      for (int k = 0; k < len / 2; k++) {
        const int a = i + k, b = i + k + len / 2;
        const float tr = re[b] * cr - im[b] * ci, ti = re[b] * ci + im[b] * cr;
        re[b] = re[a] - tr; im[b] = im[a] - ti;
        re[a] += tr; im[a] += ti;
        const float ncr = cr * wr - ci * wi;
        ci = cr * wi + ci * wr;
        cr = ncr;
      }
    }
  }
}

}  // namespace

VoiceFeatures extractVoiceFeatures(const int16_t *pcm, size_t n) {
  VoiceFeatures f;
  const size_t pad = EDGE_FILTFILT_PADLEN;
  const int nper = EDGE_NPERSEG, step = EDGE_NPERSEG - EDGE_NOVERLAP;
  if (n <= pad + 1 || n < (size_t)nper) return f;

  float *data = (float *)edgeAlloc(n * sizeof(float));
  double *ext = (double *)edgeAlloc((n + 2 * pad) * sizeof(double));
  if (!data || !ext) {
    free(data);
    free(ext);
    return f;
  }
  double total = 0.0;
  for (size_t i = 0; i < n; i++) {
    data[i] = (float)pcm[i] / 32768.0f;
    total += (double)data[i] * data[i];
  }
  f.rms = sqrt(total / n);

  // 1. High-frequency energy ratio: zero-phase (filtfilt, odd padding) Butterworth high-pass.
  for (size_t i = 0; i < pad; i++) ext[i] = 2.0f * data[0] - data[pad - i];
  for (size_t i = 0; i < n; i++) ext[pad + i] = data[i];
  for (size_t i = 0; i < pad; i++) ext[pad + n + i] = 2.0f * data[n - 1] - data[n - 2 - i];
  const size_t m = n + 2 * pad;
  lfilterInPlace(ext, m, ext[0]);
  for (size_t i = 0; i < m / 2; i++) {  // reverse
    double t = ext[i]; ext[i] = ext[m - 1 - i]; ext[m - 1 - i] = t;
  }
  lfilterInPlace(ext, m, ext[0]);
  double hf = 0.0;
  for (size_t i = pad; i < pad + n; i++) hf += ext[i] * ext[i];  // order doesn't matter for the energy
  f.hfRatio = hf / (total + 1e-9);
  free(ext);

  // 2–3. Spectrogram (scipy defaults: Tukey(0.25) window, nperseg 512, noverlap 64,
  //      constant detrend, one-sided PSD density) -> centroid std and energy variance.
  float winsq = 0.0f;
  for (int k = 0; k < nper; k++) winsq += EDGE_TUKEY[k] * EDGE_TUKEY[k];
  const float scale = (float)(1.0 / ((double)EDGE_SAMPLE_RATE * winsq));
  const size_t nseg = (n - EDGE_NOVERLAP) / step;
  double *centroid = (double *)edgeAlloc(nseg * sizeof(double));
  double *energy = (double *)edgeAlloc(nseg * sizeof(double));
  float re[EDGE_NPERSEG], im[EDGE_NPERSEG];
  if (!centroid || !energy) {
    free(data); free(centroid); free(energy);
    return f;
  }
  for (size_t t = 0; t < nseg; t++) {
    const float *seg = data + t * step;
    float mean = 0.0f;
    for (int k = 0; k < nper; k++) mean += seg[k];
    mean /= nper;
    for (int k = 0; k < nper; k++) {
      re[k] = (seg[k] - mean) * EDGE_TUKEY[k];
      im[k] = 0.0f;
    }
    fft(re, im, nper);
    double sumS = 0.0, sumFS = 0.0, sumS2 = 0.0;
    for (int k = 0; k <= nper / 2; k++) {
      float s = (re[k] * re[k] + im[k] * im[k]) * scale;
      if (k > 0 && k < nper / 2) s *= 2.0f;
      const double freq = (double)k * EDGE_SAMPLE_RATE / nper;
      sumS += s;
      sumFS += freq * s;
      sumS2 += (double)s * s;
    }
    centroid[t] = sumFS / (sumS + 1e-9);
    energy[t] = sumS2;
  }
  double cm = 0.0, emax = 0.0;
  for (size_t t = 0; t < nseg; t++) {
    cm += centroid[t];
    if (energy[t] > emax) emax = energy[t];
  }
  cm /= nseg;
  double cv = 0.0, em = 0.0;
  for (size_t t = 0; t < nseg; t++) {
    cv += (centroid[t] - cm) * (centroid[t] - cm);
    energy[t] /= (emax + 1e-9);
    em += energy[t];
  }
  em /= nseg;
  double ev = 0.0;
  for (size_t t = 0; t < nseg; t++) ev += (energy[t] - em) * (energy[t] - em);
  f.centroidStd = sqrt(cv / nseg);
  f.energyVariance = ev / nseg;
  f.ok = true;
  free(data); free(centroid); free(energy);
  return f;
}

VoiceScore classifyVoice(const VoiceFeatures &f) {
  VoiceScore s;
  if (!f.ok) return s;
  const double feats[3] = {f.hfRatio, f.centroidStd, f.energyVariance};
  double z[3];
  for (int i = 0; i < 3; i++) z[i] = (log(feats[i] > 1e-12 ? feats[i] : 1e-12) - EDGE_VM_MU[i]) / EDGE_VM_SD[i];
  // Speech gate (same as the server): no score for silence or a steady tone.
  if (z[1] < EDGE_VM_MIN_CENTROID_Z || f.rms < EDGE_VM_MIN_RMS) return s;
  s.speech = true;
  s.modelScore = EDGE_VM_W[0] + EDGE_VM_W[1] * z[0] + EDGE_VM_W[2] * z[1] + EDGE_VM_W[3] * z[2];
  const double shift = log(EDGE_VM_FLAG_LINE / (1.0 - EDGE_VM_FLAG_LINE)) - EDGE_VM_THRESHOLD;
  s.liveness = 1.0 / (1.0 + exp(-(s.modelScore + shift)));
  return s;
}
