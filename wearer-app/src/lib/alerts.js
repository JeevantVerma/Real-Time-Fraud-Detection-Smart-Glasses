// Notification + vibration for each new verdict.
//
// Android Chrome does not allow `new Notification()` from a page; it has to go
// through the service worker (registration.showNotification). Desktop browsers
// accept either, so the service worker is tried first and the constructor is the
// fallback. Vibration only works after the user has tapped the page once.

import { verdictMeta } from './verdicts'

export const notificationsSupported = () => typeof window !== 'undefined' && 'Notification' in window

export const permission = () => (notificationsSupported() ? Notification.permission : 'unsupported')

export async function requestPermission() {
  if (!notificationsSupported()) return 'unsupported'
  try {
    return await Notification.requestPermission()
  } catch {
    return Notification.permission
  }
}

function vibrate(pattern) {
  try {
    // Before the first tap Chrome blocks vibrate() and logs an error; skip it.
    if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return
    if (navigator.vibrate) navigator.vibrate(pattern)
  } catch {
    /* not supported, or no user gesture yet */
  }
}

async function showNotification(title, options) {
  if (permission() !== 'granted') return false
  try {
    const reg = await navigator.serviceWorker?.getRegistration()
    if (reg) {
      await reg.showNotification(title, options)
      return true
    }
  } catch {
    /* fall through to the page-level API */
  }
  try {
    new Notification(title, options)
    return true
  } catch {
    return false
  }
}

export async function alertVerdict(event, settings) {
  const meta = verdictMeta(event.verdict)
  const visible = document.visibilityState === 'visible'
  // In the foreground, vibrate from the page; in the background, let the
  // notification carry the pattern (and keep it silent when the page did it).
  if (settings.vibration && visible) vibrate(meta.vibrate)
  if (!settings.notifications) return
  await showNotification(event.simulated ? `[SIMULATED] ${meta.name}` : meta.name, {
    body: event.recommended_action,
    tag: 'verdict',
    renotify: true,
    requireInteraction: event.verdict === 'HIGH_RISK_IMPERSONATION',
    icon: '/icon-192.png',
    badge: '/icon-192.png',
    vibrate: settings.vibration && !visible ? meta.vibrate : undefined,
    silent: visible && settings.vibration ? true : undefined,
    data: { id: event.id },
  })
}
