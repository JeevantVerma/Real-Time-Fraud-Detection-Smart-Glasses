// Client for the gateway's app-facing interface (wearer-app brief, section 2).
// The base URL is configurable in Settings; everything else is fixed.

export function normaliseBase(url) {
  return (url || '').trim().replace(/\/+$/, '')
}

async function request(base, path, { method = 'GET', body, timeoutMs = 5000 } = {}) {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    const res = await fetch(normaliseBase(base) + path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: ctrl.signal,
    })
    if (!res.ok) throw new Error(`Gateway answered ${res.status}`)
    return await res.json()
  } catch (err) {
    if (err.name === 'AbortError') throw new Error('Gateway did not answer in time')
    if (err instanceof TypeError) throw new Error('Cannot reach the gateway')
    throw err
  } finally {
    clearTimeout(timer)
  }
}

export const startSession = (base, { scenario, callerNumber, callerLink }) =>
  request(base, '/app/session', {
    method: 'POST',
    body: {
      scenario,
      caller_number: callerNumber?.trim() || null,
      caller_link: callerLink?.trim() || null,
    },
  })

export const getStatus = (base) => request(base, '/app/status', { timeoutMs: 4000 })

export const getHistory = (base, limit = 50) =>
  request(base, `/app/history?limit=${limit}`).then((r) => r.verdicts || [])

export function streamUrl(base) {
  return normaliseBase(base).replace(/^http/i, 'ws') + '/app/stream'
}
