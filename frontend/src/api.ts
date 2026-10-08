export interface Incident {
  id: string
  name: string
  departement: string
  n_steps: number
  step_minutes: number
  duration_min: number
  t0: string
  polygons_semantics: string
  created_at: string
}

export interface Finding {
  id: string
  kind: string
  severity: 'critical' | 'high' | 'medium' | 'low'
  title: string
  eta_min: number | null
  evac_window_min: number | null
  doctrine: string[]
  data_quality: string
  geometry_ref: {
    type: string
    coordinates?: any
    osm_id?: string
  }
  details: Record<string, any>
}

export interface Brief {
  version: number
  created_at: string
  source: 'generated' | 'edited'
  markdown: string
  model: string
  outdated: boolean
  rendition_tokens: number
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  created_at: string
  focus?: any
  citations: string[]
}

const API_BASE = ''

export async function fetchHealth() {
  const res = await fetch(`${API_BASE}/health`)
  return res.json()
}

export async function fetchConfig() {
  const res = await fetch(`${API_BASE}/config`)
  return res.json()
}

export async function listIncidents(): Promise<Incident[]> {
  const res = await fetch(`${API_BASE}/incidents`)
  return res.json()
}

export async function getIncident(id: string): Promise<Incident> {
  const res = await fetch(`${API_BASE}/incidents/${id}`)
  return res.json()
}

export async function createIncident(formData: FormData): Promise<Incident> {
  const res = await fetch(`${API_BASE}/incidents`, {
    method: 'POST',
    body: formData,
  })
  if (!res.ok) {
    const err = await res.json()
    throw new Error(err?.error?.message || 'Erreur lors de la création')
  }
  return res.json()
}

export async function validateIncidentFile(formData: FormData) {
  const res = await fetch(`${API_BASE}/incidents/validate`, {
    method: 'POST',
    body: formData,
  })
  return res.json()
}

export async function getSituation(id: string) {
  const res = await fetch(`${API_BASE}/incidents/${id}/situation`)
  if (!res.ok) return null
  return res.json()
}

export async function getFindings(id: string): Promise<Finding[]> {
  const res = await fetch(`${API_BASE}/incidents/${id}/findings`)
  if (!res.ok) return []
  return res.json()
}

export async function queryEtaPoint(id: string, lon: number, lat: number) {
  const res = await fetch(`${API_BASE}/incidents/${id}/eta?lon=${lon}&lat=${lat}`)
  if (!res.ok) return null
  return res.json()
}

export async function getLayerGeoJson(id: string, layerName: string) {
  const res = await fetch(`${API_BASE}/incidents/${id}/layers/${layerName}`)
  if (!res.ok) return null
  return res.json()
}

export async function listBriefs(id: string): Promise<Brief[]> {
  const res = await fetch(`${API_BASE}/incidents/${id}/briefs`)
  if (!res.ok) return []
  return res.json()
}

export async function updateBrief(id: string, markdown: string): Promise<Brief> {
  const res = await fetch(`${API_BASE}/incidents/${id}/briefs`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ markdown }),
  })
  return res.json()
}

export async function getChatHistory(id: string): Promise<ChatMessage[]> {
  const res = await fetch(`${API_BASE}/incidents/${id}/chat`)
  if (!res.ok) return []
  return res.json()
}

export async function clearChatHistory(id: string) {
  await fetch(`${API_BASE}/incidents/${id}/chat`, { method: 'DELETE' })
}

export async function streamBriefGenerate(
  id: string,
  onToken: (tok: string) => void,
  onDone: (version: number) => void,
  onError: (err: string) => void
) {
  const res = await fetch(`${API_BASE}/incidents/${id}/brief/generate`, { method: 'POST' })
  if (!res.ok || !res.body) {
    onError('Erreur de démarrage de génération')
    return
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n\n')
    buffer = lines.pop() || ''

    for (const chunk of lines) {
      if (!chunk.trim()) continue
      const eventMatch = chunk.match(/event:\s*(\w+)/)
      const dataMatch = chunk.match(/data:\s*(.+)/)
      const event = eventMatch ? eventMatch[1] : 'token'
      const dataStr = dataMatch ? dataMatch[1] : ''

      if (event === 'token') {
        try {
          const parsed = JSON.parse(dataStr)
          onToken(parsed.text)
        } catch {}
      } else if (event === 'done') {
        try {
          const parsed = JSON.parse(dataStr)
          onDone(parsed.version)
        } catch {
          onDone(1)
        }
      } else if (event === 'error') {
        onError(dataStr)
      }
    }
  }
}

export async function streamChat(
  id: string,
  question: string,
  focus: any,
  onToken: (tok: string) => void,
  onDone: () => void,
  onError: (err: string) => void
) {
  const res = await fetch(`${API_BASE}/incidents/${id}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, focus }),
  })
  if (!res.ok || !res.body) {
    onError('Erreur d’envoi de la question')
    return
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n\n')
    buffer = lines.pop() || ''

    for (const chunk of lines) {
      if (!chunk.trim()) continue
      const eventMatch = chunk.match(/event:\s*(\w+)/)
      const dataMatch = chunk.match(/data:\s*(.+)/)
      const event = eventMatch ? eventMatch[1] : 'token'
      const dataStr = dataMatch ? dataMatch[1] : ''

      if (event === 'token') {
        try {
          const parsed = JSON.parse(dataStr)
          onToken(parsed.token)
        } catch {}
      } else if (event === 'done') {
        onDone()
      } else if (event === 'error') {
        onError(dataStr)
      }
    }
  }
}
