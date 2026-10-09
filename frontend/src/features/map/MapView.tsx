import { useEffect, useRef, useState } from 'react'
import * as maplibregl from 'maplibre-gl'
import type { FeatureCollection } from 'geojson'
import { api } from '../../api/client'
import type { Finding, Focus, LayerCatalog } from '../../api/types'
import { circlePolygon, firstLonLat, fmtClock, fmtElapsed, fmtEta } from '../../lib/format'
import { type BasemapId, baseStyle, setBasemap, setBrightness } from './basemaps'
import { CLUSTER_LAYERS, INTERACTIVE, addFocus, addRaster, addVector, applyTime, registerIcons, removeAll, setVisible } from './layers'

interface Props {
  incidentId: string | null
  t0: string | undefined
  catalog: LayerCatalog | null
  enabled: Record<string, boolean>
  timeMin: number
  basemap: BasemapId
  brightness: number
  focus: Focus | null
  selected: Finding | null
  onFocus: (lonLat: [number, number]) => void
}

// the worker files are copied to /maplibre by scripts/copy-maplibre-worker.mjs
maplibregl.setWorkerUrl(new URL('/maplibre/maplibre-gl-worker.mjs', window.location.origin).href)

/** Image-source corners (NW, NE, SE, SW) of a [west, south, east, north] box. */
function cornersOf(b: number[]): [[number, number], [number, number], [number, number], [number, number]] {
  return [[b[0], b[3]], [b[2], b[3]], [b[2], b[1]], [b[0], b[1]]]
}

/** Always-visible north arrow that turns with the map; click to reset the bearing. */
class NorthArrow implements maplibregl.IControl {
  private el?: HTMLElement
  private map?: maplibregl.Map
  private sync = () => {
    const svg = this.el?.querySelector('svg')
    if (svg && this.map) svg.style.transform = `rotate(${-this.map.getBearing()}deg)`
  }

  onAdd(map: maplibregl.Map) {
    this.map = map
    const el = document.createElement('div')
    el.className = 'maplibregl-ctrl maplibregl-ctrl-group north-arrow'
    el.title = 'Nord (clic : réorienter la carte)'
    el.innerHTML =
      '<button type="button" aria-label="Nord"><svg viewBox="0 0 24 24" width="22" height="22"><path d="M12 2 18 21 12 17 6 21Z" fill="#c2410c" stroke="#551530" stroke-width="1.2" stroke-linejoin="round"/><text x="12" y="12.5" text-anchor="middle" font-size="7.5" font-weight="700" fill="#fff">N</text></svg></button>'
    el.onclick = () => map.resetNorth()
    this.el = el
    map.on('rotate', this.sync)
    return el
  }

  onRemove() {
    this.map?.off('rotate', this.sync)
    this.el?.remove()
  }
}

const KIND_LABEL: Record<string, string> = {
  school: 'École / enseignement',
  hospital: 'Hôpital / clinique',
  care_home: 'Établissement pour personnes âgées',
  lodging: 'Hébergement',
  other_erp: 'Établissement recevant du public',
}

function row(label: string, value: string): HTMLElement {
  const d = document.createElement('div')
  d.className = 'pop-row'
  const a = document.createElement('span')
  a.className = 'muted'
  a.textContent = label
  const b = document.createElement('strong')
  b.textContent = value
  d.append(a, b)
  return d
}

export function MapView({ incidentId, t0, catalog, enabled, timeMin, basemap, brightness, focus, selected, onFocus }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const [ready, setReady] = useState(false)
  const generation = useRef(0)
  const loaded = useRef(new Set<string>())
  const polyTimes = useRef<number[]>([])
  const popup = useRef<maplibregl.Popup | null>(null)

  // latest props for event handlers registered once
  const live = useRef({ incidentId, t0, timeMin, onFocus })
  live.current = { incidentId, t0, timeMin, onFocus }
  const timeRef = useRef(timeMin)
  timeRef.current = timeMin

  // ---- init
  useEffect(() => {
    if (!box.current || mapRef.current) return
    const map = new maplibregl.Map({
      container: box.current,
      style: baseStyle(basemap),
      center: [2.67, 43.1],
      zoom: 10,
      attributionControl: { compact: true },
    })
    map.addControl(new maplibregl.NavigationControl({ visualizePitch: false, showCompass: false }), 'top-right')
    map.addControl(new NorthArrow(), 'top-right')
    map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left')
    map.on('load', () => {
      registerIcons(map)
      addFocus(map)
      setReady(true)
    })
    map.on('click', (e: maplibregl.MapMouseEvent) => {
      const { incidentId: id, t0: start, onFocus: pick } = live.current
      const layers = INTERACTIVE.filter((l) => map.getLayer(l))
      const hit = layers.length ? map.queryRenderedFeatures(e.point, { layers })[0] : undefined
      if (hit && CLUSTER_LAYERS.includes(hit.layer.id)) {
        // a cluster: zoom in until it breaks up
        const src = map.getSource(hit.layer.id.split(':')[0]) as maplibregl.GeoJSONSource
        const clusterId = Number(hit.properties?.cluster_id)
        void src.getClusterExpansionZoom(clusterId).then((z) => map.easeTo({ center: e.lngLat, zoom: z + 0.3 }))
        return
      }
      const { lng, lat } = e.lngLat
      const node = document.createElement('div')
      const title = document.createElement('div')
      title.className = 'pop-title'
      node.appendChild(title)
      const askBtn = document.createElement('button')
      askBtn.className = 'btn pop-btn'
      askBtn.textContent = 'Poser une question ici'
      askBtn.onclick = () => {
        pick([lng, lat])
        popup.current?.remove()
      }
      const finish = () => {
        node.appendChild(askBtn)
        popup.current?.remove()
        popup.current = new maplibregl.Popup({ maxWidth: '280px' }).setLngLat([lng, lat]).setDOMContent(node).addTo(map)
      }
      const p = (hit?.properties ?? {}) as Record<string, unknown>
      const etaOf = (v: unknown) => (typeof v === 'number' ? v : null)
      if (hit) {
        const src = hit.layer.id.split(':')[0]
        if (src === 'sites') {
          title.textContent = String(p.name || 'Site sensible')
          node.appendChild(row('Type', KIND_LABEL[String(p.site_kind)] ?? String(p.site_kind)))
          node.appendChild(row('Atteint', `${fmtEta(etaOf(p.eta_min))}${etaOf(p.eta_min) ? ` (${fmtClock(start, etaOf(p.eta_min)!)})` : ''}`))
          if (typeof p.evac_window_min === 'number') node.appendChild(row("Fenêtre d'évacuation", `${Math.round(p.evac_window_min)} min`))
        } else if (src === 'buildings') {
          title.textContent = `Bâtiment${p.type ? ` (${String(p.type)})` : ''}`
          node.appendChild(row('Atteint', fmtEta(etaOf(p.eta_min))))
        } else if (src === 'roads') {
          title.textContent = `Route (${String(p.fclass)})${p.name ? ` — ${String(p.name)}` : ''}`
          node.appendChild(row('Coupée par le feu', etaOf(p.eta_min) === null ? 'jamais' : fmtElapsed(etaOf(p.eta_min)!)))
        } else if (src === 'polygons') {
          title.textContent = `Périmètre ${fmtElapsed(Number(p.time_min))}`
          node.appendChild(row('Surface', `${Number(p.area_ha).toLocaleString('fr-FR')} ha`))
        } else if (src === 'fire_stations') {
          title.textContent = String(p.name || 'Caserne de pompiers')
        } else {
          title.textContent = src === 'power' ? 'Ligne électrique' : 'Conduite de gaz'
          node.appendChild(row('Atteinte', fmtEta(etaOf(p.eta_min))))
        }
        finish()
      } else if (id) {
        title.textContent = `${lat.toFixed(4)}°N, ${lng.toFixed(4)}°E`
        api
          .eta(id, lng, lat)
          .then((r) => node.appendChild(row('Arrivée du feu', r.eta_min === null ? 'non atteint' : `${fmtElapsed(r.eta_min)} (${fmtClock(start, r.eta_min)})`)))
          .catch(() => node.appendChild(row('Arrivée du feu', 'indisponible')))
          .finally(finish)
      }
    })
    mapRef.current = map
    return () => {
      map.remove()
      mapRef.current = null
      setReady(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // ---- incident change: reset layers and frame the fire
  useEffect(() => {
    const map = mapRef.current
    if (!map || !ready) return
    generation.current++
    removeAll(map)
    addFocus(map)
    loaded.current.clear()
    polyTimes.current = []
    popup.current?.remove()
    if (catalog?.bbox) {
      const [w, s, e, n] = catalog.bbox
      map.fitBounds([[w, s], [e, n]], { padding: { top: 70, bottom: 120, left: 340, right: 60 }, duration: 0 })
    }
  }, [incidentId, ready, catalog])

  // ---- context layers follow the viewport: the whole département is reachable by panning
  const refreshView = useRef<() => void>(() => undefined)
  refreshView.current = () => {
    const map = mapRef.current
    if (!map || !incidentId || !catalog) return
    const gen = generation.current
    const b = map.getBounds()
    const view = { bbox: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()], zoom: map.getZoom() }
    for (const l of catalog.layers) {
      if (!enabled[l.id] || !loaded.current.has(l.id)) continue
      if (l.kind === 'raster') {
        const img = map.getSource(l.id) as maplibregl.ImageSource | undefined
        img?.updateImage({ url: api.rasterUrl(incidentId, l.id, view.bbox), coordinates: cornersOf(view.bbox) })
        continue
      }
      if (l.id === 'polygons') continue
      api
        .layer(incidentId, l.id, view)
        .then((data) => {
          const src = map.getSource(l.id) as maplibregl.GeoJSONSource | undefined
          if (generation.current === gen && src) src.setData(data)
        })
        .catch(() => undefined)
    }
  }
  useEffect(() => {
    const map = mapRef.current
    if (!map || !ready) return
    let timer: ReturnType<typeof setTimeout>
    const onMove = () => {
      clearTimeout(timer)
      timer = setTimeout(() => refreshView.current(), 350)
    }
    map.on('moveend', onMove)
    return () => {
      clearTimeout(timer)
      map.off('moveend', onMove)
    }
  }, [ready])

  // ---- layer toggles (lazy load on first enable)
  useEffect(() => {
    const map = mapRef.current
    if (!map || !ready || !incidentId || !catalog) return
    const gen = generation.current
    for (const l of catalog.layers) {
      if (!l.available) continue
      const on = !!enabled[l.id]
      if (loaded.current.has(l.id)) {
        setVisible(map, l.id, on)
        continue
      }
      if (!on) continue
      loaded.current.add(l.id)
      const done = () => {
        if (generation.current !== gen) return
        applyTime(map, timeRef.current, polyTimes.current)
      }
      if (l.kind === 'raster') {
        const b = map.getBounds()
        const box = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()]
        addRaster(map, l.id, api.rasterUrl(incidentId, l.id, box), cornersOf(box))
      } else {
        const b = map.getBounds()
        const view = l.id === 'polygons' ? undefined : { bbox: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()], zoom: map.getZoom() }
        api
          .layer(incidentId, l.id, view)
          .then((data: FeatureCollection) => {
            if (generation.current !== gen || map.getSource(l.id)) return
            if (l.id === 'polygons') {
              polyTimes.current = data.features.map((f) => Number(f.properties?.time_min)).sort((a, b) => a - b)
            }
            addVector(map, l.id, data, timeRef.current)
            done()
          })
          .catch(() => loaded.current.delete(l.id))
      }
    }
  }, [enabled, catalog, incidentId, ready])

  // ---- time slider
  useEffect(() => {
    const map = mapRef.current
    if (map && ready) applyTime(map, timeMin, polyTimes.current)
  }, [timeMin, ready])

  // ---- basemap
  useEffect(() => {
    const map = mapRef.current
    if (map && ready) setBasemap(map, basemap)
  }, [basemap, ready])

  useEffect(() => {
    const map = mapRef.current
    if (map && ready) setBrightness(map, brightness)
  }, [brightness, ready])

  // ---- chat focus area
  useEffect(() => {
    const map = mapRef.current
    const src = map?.getSource('focus') as maplibregl.GeoJSONSource | undefined
    if (!src) return
    src.setData(
      focus
        ? { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [circlePolygon(focus.coordinates[0], focus.coordinates[1], focus.radius_m)] } }
        : { type: 'FeatureCollection', features: [] },
    )
  }, [focus, ready])

  // ---- fly to the selected finding
  useEffect(() => {
    const map = mapRef.current
    const pt = selected ? firstLonLat(selected.geometry_ref?.coordinates) : null
    if (map && pt) map.flyTo({ center: pt, zoom: Math.max(map.getZoom(), 14), duration: 900 })
  }, [selected])

  return <div ref={box} className="map-canvas" />
}
