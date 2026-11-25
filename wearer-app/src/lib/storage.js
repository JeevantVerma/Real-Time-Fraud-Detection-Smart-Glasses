// Small localStorage wrapper. Storage can be unavailable (private mode, blocked
// site data), so every read and write is guarded and falls back to defaults.
// Only settings and the current session's metadata are kept here: never audio,
// images, ID photos or verdict history.

export function load(key, fallback) {
  try {
    const raw = localStorage.getItem(key)
    return raw == null ? fallback : { ...fallback, ...JSON.parse(raw) }
  } catch {
    return fallback
  }
}

export function save(key, value) {
  try {
    if (value == null) localStorage.removeItem(key)
    else localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* ignore: the app keeps working with in-memory state */
  }
}

export const DEFAULT_SETTINGS = {
  baseUrl: 'http://localhost:8080',
  notifications: true,
  vibration: true,
  alertsPrompted: false,
}
