const BASE = import.meta.env.VITE_API_URL || '/api'

export const tokens = {
  get access() { return localStorage.getItem('ocgc.access') },
  get refresh() { return localStorage.getItem('ocgc.refresh') },
  set(access: string, refresh?: string) {
    localStorage.setItem('ocgc.access', access)
    if (refresh) localStorage.setItem('ocgc.refresh', refresh)
  },
  clear() { localStorage.removeItem('ocgc.access'); localStorage.removeItem('ocgc.refresh') },
}

export class ApiError extends Error {
  constructor(public status: number, public data: any) { super(`HTTP ${status}`) }
  /** Primer mensaje legible de un error de DRF. */
  get detail(): string {
    const d = this.data
    if (!d) return 'No se pudo completar la petición.'
    if (typeof d === 'string') return d
    if (d.detail) return String(d.detail)
    const first = Object.values(d)[0]
    return String(Array.isArray(first) ? first[0] : first)
  }
}

let onSessionExpired: () => void = () => {}
export const setSessionExpiredHandler = (fn: () => void) => { onSessionExpired = fn }

// El refresh rota y se invalida: si varias peticiones fallan a la vez, comparten un único refresco.
let refreshing: Promise<boolean> | null = null
function refreshAccess(): Promise<boolean> {
  refreshing ??= (async () => {
    const refresh = tokens.refresh
    if (!refresh) return false
    const res = await fetch(`${BASE}/auth/refresh/`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh }),
    })
    if (!res.ok) return false
    const data = await res.json()
    tokens.set(data.access, data.refresh)
    return true
  })().finally(() => { refreshing = null })
  return refreshing
}

export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown; auth?: boolean; blob?: boolean } = {}): Promise<T> {
  const { json, auth = true, blob = false, ...rest } = init
  const send = () => {
    const headers = new Headers(rest.headers)
    if (json !== undefined) headers.set('Content-Type', 'application/json')
    if (auth && tokens.access) headers.set('Authorization', `Bearer ${tokens.access}`)
    return fetch(`${BASE}${path}`, { ...rest, headers, body: json !== undefined ? JSON.stringify(json) : rest.body })
  }
  let res = await send()
  if (res.status === 401 && auth && tokens.refresh) {
    if (await refreshAccess()) res = await send()
    else { tokens.clear(); onSessionExpired() }
  }
  if (blob && res.ok) return (await res.blob()) as T
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data)
  return data as T
}

/** Convierte la URL absoluta de `next` (paginación DRF) en una ruta relativa a la API. */
export const relPath = (url: string) => { const u = new URL(url, location.origin); return u.pathname.replace(/^.*?\/api/, '') + u.search }
