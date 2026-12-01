import { useCallback, useEffect, useState } from 'react'
import { api } from './api/client'
import type { Brief, BuildStatus, Finding, Focus, Health, Incident, LayerCatalog, Weather } from './api/types'
import { Header } from './components/Header'
import { SidePanel } from './components/SidePanel'
import { IncidentModal } from './features/incidents/IncidentModal'
import type { BasemapId } from './features/map/basemaps'
import { WeatherCard } from './features/map/WeatherCard'
import { Legend } from './features/map/Legend'
import { LayerPanel } from './features/map/LayerPanel'
import { MapView } from './features/map/MapView'
import { TimeSlider } from './features/map/TimeSlider'

const store = {
  get: (k: string) => {
    try {
      return localStorage.getItem(k)
    } catch {
      return null
    }
  },
  set: (k: string, v: string) => {
    try {
      localStorage.setItem(k, v)
    } catch {
      /* private mode */
    }
  },
}

export default function App({ user, onLogout }: { user: string; onLogout: () => void }) {
  const [theme, setTheme] = useState<'dark' | 'light'>(store.get('theme') === 'light' ? 'light' : 'dark')
  const [health, setHealth] = useState<Health | null>(null)
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [activeId, setActiveId] = useState<string | null>(store.get('incident'))
  const [incident, setIncident] = useState<Incident | null>(null)
  const [status, setStatus] = useState<BuildStatus | null>(null)
  const [buildKick, setBuildKick] = useState(0) // bumped when a rebuild is requested, restarts the status loop

  const [findings, setFindings] = useState<Finding[]>([])
  const [dataGaps, setDataGaps] = useState<string[]>([])
  const [weather, setWeather] = useState<Weather | undefined>()
  const [briefs, setBriefs] = useState<Brief[]>([])
  const [catalog, setCatalog] = useState<LayerCatalog | null>(null)
  const [enabled, setEnabled] = useState<Record<string, boolean>>({})

  const [timeMin, setTimeMin] = useState(0)
  const [basemap, setBasemap] = useState<BasemapId>('ign')
  const [layersOpen, setLayersOpen] = useState(true)
  const [brightness, setBrightness] = useState(100)
  const [focus, setFocus] = useState<Focus | null>(null)
  const [selected, setSelected] = useState<Finding | null>(null)
  const [tab, setTab] = useState<'findings' | 'doctrine' | 'brief' | 'chat'>('findings')
  const [modal, setModal] = useState(false)

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    store.set('theme', theme)
  }, [theme])

  const refreshList = useCallback(async () => {
    const list = await api.incidents().catch(() => [] as Incident[])
    setIncidents(list)
    setIncident((cur) => (cur ? (list.find((i) => i.id === cur.id) ?? cur) : cur)) // picks up a rename
    setActiveId((cur) => (cur && list.some((i) => i.id === cur) ? cur : (list[0]?.id ?? null)))
  }, [])

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null))
    void refreshList()
  }, [refreshList])

  const loadResults = useCallback(async (id: string) => {
    const [f, s, b, c] = await Promise.all([
      api.findings(id).catch(() => [] as Finding[]),
      api.situation(id).catch(() => null),
      api.briefs(id).catch(() => [] as Brief[]),
      api.layers(id).catch(() => null),
    ])
    setFindings(f)
    setDataGaps(s?.data_gaps ?? [])
    setWeather(s?.weather)
    setBriefs(b)
    setCatalog(c)
    if (c) setEnabled((cur) => (Object.keys(cur).length ? cur : Object.fromEntries(c.layers.map((l) => [l.id, l.default]))))
  }, [])

  // load the active incident
  useEffect(() => {
    if (!activeId) {
      setIncident(null)
      setCatalog(null)
      setFindings([])
      setWeather(undefined)
      return
    }
    store.set('incident', activeId)
    setSelected(null)
    setFocus(null)
    setCatalog(null)
    let cancelled = false
    api
      .incident(activeId)
      .then((inc) => {
        if (cancelled) return
        setIncident(inc)
        setTimeMin(inc.duration_min)
      })
      .catch(() => {
        // the incident no longer exists (deleted): fall back to the empty state
        if (cancelled) return
        setIncident(null)
        setActiveId(null)
        store.set('incident', '')
      })
    void loadResults(activeId)
    return () => {
      cancelled = true
    }
  }, [activeId, loadResults])

  // follow a running build, then reload results
  useEffect(() => {
    if (!activeId) return
    let stop = false
    const tick = async () => {
      const s = await api.status(activeId).catch(() => null)
      if (stop) return
      setStatus(s)
      if (s?.state === 'running') window.setTimeout(tick, 2000)
      else if (s?.state === 'done') void loadResults(activeId)
    }
    // after a requested rebuild, give the background job time to mark itself running
    const first = window.setTimeout(tick, buildKick ? 1500 : 0)
    return () => {
      stop = true
      window.clearTimeout(first)
    }
  }, [activeId, loadResults, buildKick])

  const running = status?.state === 'running'

  const refreshWeather = async () => {
    if (!activeId) return
    try {
      await api.refreshWeather(activeId)
    } catch (e) {
      window.alert((e as Error).message)
      return
    }
    setStatus({ state: 'running', steps: [] })
    api.briefs(activeId).then(setBriefs).catch(() => undefined) // shows the "obsolète" banner now
    setBuildKick((k) => k + 1)
  }
  const step = status?.steps.find((s) => s.state === 'running')?.name

  return (
    <div className="app">
      <Header
        incident={incident}
        health={health}
        theme={theme}
        onToggleTheme={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
        onOpenIncidents={() => setModal(true)}
        user={user}
        onLogout={onLogout}
      />
      <div className="main">
        <div className="map-area">
          <MapView
            incidentId={activeId}
            t0={incident?.t0}
            catalog={catalog}
            enabled={enabled}
            timeMin={timeMin}
            basemap={basemap}
            brightness={brightness}
            focus={focus}
            selected={selected}
            onFocus={(c) => {
              setFocus({ type: 'point', coordinates: c, radius_m: 1000 })
              setTab('chat')
            }}
          />
          {catalog && (
            <LayerPanel
              layers={catalog.layers}
              enabled={enabled}
              onToggle={(id) => setEnabled((e) => ({ ...e, [id]: !e[id] }))}
              basemap={basemap}
              onBasemap={setBasemap}
              open={layersOpen}
              onOpen={setLayersOpen}
              brightness={brightness}
              onBrightness={setBrightness}
            />
          )}
          {incident && <WeatherCard weather={weather} timeMin={timeMin} onRefresh={() => void refreshWeather()} refreshing={running} />}
          <Legend enabled={enabled} durationH={(incident?.duration_min ?? 720) / 60} />
          {incident && <TimeSlider durationMin={incident.duration_min} value={timeMin} t0={incident.t0} onChange={setTimeMin} />}
          {running && (
            <div className="map-card build-banner">
              <span className="spinner" /> Analyse en cours{step ? ` · ${step}` : ''}…
            </div>
          )}
          {!activeId && (
            <div className="map-card build-banner">
              <button className="btn primary" onClick={() => setModal(true)}>
                Ouvrir ou créer un sinistre
              </button>
            </div>
          )}
        </div>
        {activeId && (
          <SidePanel
            incidentId={activeId}
            findings={findings}
            dataGaps={dataGaps}
            briefs={briefs}
            selected={selected}
            onSelect={setSelected}
            focus={focus}
            onClearFocus={() => setFocus(null)}
            onBriefsChanged={() => api.briefs(activeId).then(setBriefs).catch(() => undefined)}
            tab={tab}
            onTab={setTab}
          />
        )}
      </div>
      {modal && (
        <IncidentModal
          incidents={incidents}
          health={health}
          activeId={activeId}
          onSelect={(id) => {
            if (id !== activeId) {
              setEnabled({})
              setActiveId(id)
            }
          }}
          onChanged={() => void refreshList()}
          onClose={() => setModal(false)}
        />
      )}
    </div>
  )
}
