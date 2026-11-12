import type { FeatureCollection } from 'geojson'
import type {
  Brief,
  BuildStatus,
  ChatMessage,
  DoctrineCard,
  DoctrineReport,
  Finding,
  Focus,
  Health,
  Incident,
  LayerCatalog,
  SituationLite,
  ValidationReport,
} from './types'

/** Fired when the server says the session is gone, so the UI can show the login screen. */
export const UNAUTH_EVENT = 'vigie:unauthenticated'

async function json<T>(res: Response): Promise<T> {
  if (res.status === 401) window.dispatchEvent(new Event(UNAUTH_EVENT))
  if (!res.ok) {
    let msg = res.statusText
    try {
      const body = await res.json()
      msg = body?.error?.message ?? msg
    } catch {
      /* keep statusText */
    }
    throw new Error(msg)
  }
  return res.json() as Promise<T>
}

const get = <T>(url: string) => fetch(url).then((r) => json<T>(r))
const send = <T>(url: string, method: string, body?: unknown) =>
  fetch(url, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  }).then((r) => json<T>(r))

export const auth = {
  me: () => fetch('/auth/me').then((r) => (r.ok ? (r.json() as Promise<{ username: string }>) : null)),
  login: (username: string, password: string) => send<{ username: string }>('/auth/login', 'POST', { username, password }),
  register: (username: string, password: string) => send<{ username: string }>('/auth/register', 'POST', { username, password }),
  logout: () => send<unknown>('/auth/logout', 'POST'),
}

export const api = {
  health: () => get<Health>('/health'),
  incidents: () => get<Incident[]>('/incidents'),
  incident: (id: string) => get<Incident>(`/incidents/${id}`),
  status: (id: string) => get<BuildStatus>(`/incidents/${id}/status`),
  situation: (id: string) => get<SituationLite>(`/incidents/${id}/situation`),
  findings: (id: string) => get<Finding[]>(`/incidents/${id}/findings`),
  layers: (id: string) => get<LayerCatalog>(`/incidents/${id}/layers`),
  layer: (id: string, name: string, view?: { bbox: number[]; zoom: number }) =>
    get<FeatureCollection>(`/incidents/${id}/layers/${name}${view ? `?bbox=${view.bbox.map((v) => v.toFixed(5)).join(',')}&zoom=${view.zoom.toFixed(2)}` : ''}`),
  rasterMeta: (id: string, name: string) =>
    get<{ coordinates: [[number, number], [number, number], [number, number], [number, number]] }>(
      `/incidents/${id}/rasters/${name}/meta`,
    ),
  rasterUrl: (id: string, name: string, bbox: number[]) => `/incidents/${id}/rasters/${name}.png?bbox=${bbox.map((v) => v.toFixed(5)).join(',')}`,
  eta: (id: string, lon: number, lat: number) =>
    get<{ eta_min: number | null }>(`/incidents/${id}/eta?lon=${lon}&lat=${lat}`),
  briefs: (id: string) => get<Brief[]>(`/incidents/${id}/briefs`),
  cards: (id: string) => get<{ cards: DoctrineCard[] }>(`/incidents/${id}/cards`),
  doctrine: (id: string) => get<DoctrineReport>(`/incidents/${id}/doctrine`),
  saveBrief: (id: string, markdown: string) => send<Brief>(`/incidents/${id}/briefs`, 'PUT', { markdown }),
  chatHistory: (id: string) => get<ChatMessage[]>(`/incidents/${id}/chat`),
  clearChat: (id: string) => send<unknown>(`/incidents/${id}/chat`, 'DELETE'),
  rebuild: (id: string) => send<unknown>(`/incidents/${id}/build`, 'POST'),
  rename: (id: string, name: string) => send<Incident>(`/incidents/${id}`, 'PATCH', { name }),
  remove: (id: string) => send<unknown>(`/incidents/${id}`, 'DELETE'),
  validate: (fd: FormData) => fetch('/incidents/validate', { method: 'POST', body: fd }).then((r) => json<ValidationReport>(r)),
  create: (fd: FormData) => fetch('/incidents', { method: 'POST', body: fd }).then((r) => json<Incident>(r)),
}

interface SseHandlers {
  onToken: (text: string) => void
  onDone: (data: Record<string, unknown>) => void
  onError: (message: string) => void
}

/** POST then parse a Server-Sent Events stream (handles \n and \r\n framing, multi-line data). */
async function stream(url: string, body: unknown, h: SseHandlers): Promise<void> {
  let res: Response
  try {
    res = await fetch(url, {
      method: 'POST',
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    h.onError('Serveur injoignable')
    return
  }
  if (res.status === 401) window.dispatchEvent(new Event(UNAUTH_EVENT))
  if (!res.ok || !res.body) {
    try {
      h.onError((await res.json())?.error?.message ?? `Erreur ${res.status}`)
    } catch {
      h.onError(`Erreur ${res.status}`)
    }
    return
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  let finished = false
  const handle = (block: string) => {
    let event = 'message'
    const data: string[] = []
    for (const line of block.split(/\r?\n/)) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) data.push(line.slice(5).trimStart())
    }
    if (!data.length) return
    let payload: Record<string, unknown> = {}
    try {
      payload = JSON.parse(data.join('\n'))
    } catch {
      return
    }
    if (event === 'token') {
      const t = (payload.token ?? payload.text) as string | undefined
      if (t) h.onToken(t)
    } else if (event === 'done') {
      finished = true
      h.onDone(payload)
    } else if (event === 'error') {
      finished = true
      h.onError(String(payload.error ?? 'Erreur de génération'))
    }
  }
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const parts = buf.split(/\r?\n\r?\n/)
    buf = parts.pop() ?? ''
    parts.forEach(handle)
  }
  if (buf.trim()) handle(buf)
  if (!finished) h.onDone({})
}

export const streamBrief = (id: string, h: SseHandlers) => stream(`/incidents/${id}/brief/generate`, undefined, h)
export const streamChat = (id: string, question: string, focus: Focus | null, h: SseHandlers) =>
  stream(`/incidents/${id}/chat`, { question, focus }, h)
