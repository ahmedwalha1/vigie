import type { FeatureCollection } from 'geojson'
import type { ExpressionSpecification, FilterSpecification, Map as MlMap } from 'maplibre-gl'

/** Draw order, bottom to top. A layer is inserted below the first later entry already on the map. */
const STACK = ['toa', 'fuel', 'slope', 'wui', 'water', 'gas', 'power', 'roads', 'polygons', 'buildings', 'fire_stations', 'sites', 'focus']

/** Map layer ids owned by each catalog entry (bottom-most first). */
export const MAP_LAYERS: Record<string, string[]> = {
  toa: ['toa:img'],
  fuel: ['fuel:img'],
  slope: ['slope:img'],
  wui: ['wui:fill', 'wui:line'],
  water: ['water:fill', 'water:line'],
  gas: ['gas:line'],
  power: ['power:line'],
  roads: ['roads:line', 'roads:icons'],
  polygons: ['polygons:casing', 'polygons:fill', 'polygons:line', 'polygons:current'],
  buildings: ['buildings:clusters', 'buildings:count', 'buildings:dots', 'buildings:icons'],
  fire_stations: ['fire_stations:clusters', 'fire_stations:count', 'fire_stations:dots'],
  sites: ['sites:clusters', 'sites:count', 'sites:dots'],
  focus: ['focus:fill', 'focus:line'],
}

/** Layers that answer clicks, with the catalog id they come from. */
export const CLUSTER_LAYERS = ['buildings:clusters', 'sites:clusters', 'fire_stations:clusters']
export const INTERACTIVE = [...CLUSTER_LAYERS, 'sites:dots', 'buildings:icons', 'roads:icons', 'buildings:dots', 'fire_stations:dots', 'roads:line', 'power:line', 'gas:line', 'polygons:fill']

const NEVER = 99999
const MAJOR = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary']

const ICON_COLORS: Record<string, string> = { red: '#e5262b', orange: '#f28a1a', yellow: '#e8b400' }

/** Draw a round badge with a white glyph; the glyph is an SVG path in a 24x24 box. */
function badge(map: MlMap, name: string, color: string, glyph: string[]) {
  if (map.hasImage(name)) return
  const size = 56
  const c = document.createElement('canvas')
  c.width = c.height = size
  const g = c.getContext('2d')
  if (!g) return
  g.beginPath()
  g.arc(size / 2, size / 2, size / 2 - 3, 0, Math.PI * 2)
  g.fillStyle = color
  g.fill()
  g.lineWidth = 4
  g.strokeStyle = '#ffffff'
  g.stroke()
  g.translate(size / 2 - 15, size / 2 - 15)
  g.scale(30 / 24, 30 / 24)
  g.strokeStyle = '#ffffff'
  g.lineWidth = 2.2
  g.lineCap = 'round'
  g.lineJoin = 'round'
  for (const d of glyph) g.stroke(new Path2D(d))
  map.addImage(name, g.getImageData(0, 0, size, size), { pixelRatio: 2 })
}

const HOUSE = ['M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8', 'M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z']
const LANDMARK = ['M10 18v-7', 'M11.12 2.198a2 2 0 0 1 1.76.006l7.866 3.847c.476.233.31.949-.22.949H3.474c-.53 0-.695-.716-.22-.949z', 'M14 18v-7', 'M18 18v-7', 'M3 22h18', 'M6 18v-7']
const FLAME = ['M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z']
const ROAD = ['M7 21 10 3', 'M17 21 14 3', 'M12 5v3', 'M12 11v3', 'M12 17v3', 'M3 3l18 18']

/** Register the map icons (houses and cut roads, by urgency). Safe to call repeatedly. */
export function registerIcons(map: MlMap) {
  for (const [k, col] of Object.entries({ ...ICON_COLORS, blue: '#4d8fd6' })) badge(map, `bld-${k}`, col, HOUSE)
  for (const [k, col] of Object.entries({ ...ICON_COLORS, blue: '#4d8fd6' })) badge(map, `site-${k}`, col, LANDMARK)
  badge(map, 'station', '#551530', FLAME)
  badge(map, 'road-red', ICON_COLORS.red, ROAD)
  badge(map, 'road-orange', ICON_COLORS.orange, ROAD)
}
const eta: ExpressionSpecification = ['coalesce', ['get', 'eta_min'], NEVER]

/** Colour by arrival time relative to the slider time t (minutes since t0). */
export function etaColor(t: number): ExpressionSpecification {
  return [
    'case',
    ['>=', eta, NEVER], '#8fb4e3',
    ['<=', eta, t], '#ff3b30',
    ['<=', eta, t + 60], '#ff9a3c',
    ['<=', eta, t + 180], '#ffd23c',
    '#9bd0ff',
  ]
}

const reachedOr = (t: number, hit: string, miss: string): ExpressionSpecification => ['case', ['<=', eta, t], hit, miss]

const buildingIcon = (t: number): ExpressionSpecification => urgency(eta, t, ['bld-red', 'bld-orange', 'bld-yellow', 'bld-blue'])
const single: FilterSpecification = ['!', ['has', 'point_count']]
const buildingFilter = (t: number): FilterSpecification => ['all', single, ['<=', eta, t + 180]]
const siteIcon = (t: number): ExpressionSpecification => ['case', ['<=', eta, t], 'site-red', ['<=', eta, t + 60], 'site-orange', ['<=', eta, t + 180], 'site-yellow', 'site-blue']
const urgency = (e: ExpressionSpecification, t: number, names: [string, string, string, string]): ExpressionSpecification => [
  'case', ['<=', e, t], names[0], ['<=', e, t + 60], names[1], ['<=', e, t + 180], names[2], names[3],
]
const clusterIcon = (id: string, t: number): ExpressionSpecification =>
  id === 'fire_stations' ? ['literal', 'station'] : urgency(clusterEta, t, id === 'sites' ? ['site-red', 'site-orange', 'site-yellow', 'site-blue'] : ['bld-red', 'bld-orange', 'bld-yellow', 'bld-blue'])
const clusterEta: ExpressionSpecification = ['coalesce', ['get', 'minEta'], NEVER]
const roadIcon = (t: number): ExpressionSpecification => ['case', ['<=', eta, t], 'road-red', 'road-orange']
const roadFilter = (t: number): FilterSpecification => ['all', ['<=', eta, t + 60], ['in', ['get', 'fclass'], ['literal', MAJOR]]]

const HOUR_RAMP: ExpressionSpecification = [
  'interpolate', ['linear'], ['get', 'hour'],
  0, '#ffe45e', 3, '#ff9a3c', 6, '#ff453a', 9, '#d6249f', 12, '#8f2a5a',
]

const ROAD_WIDTH: ExpressionSpecification = [
  'interpolate', ['linear'], ['zoom'],
  9, ['match', ['get', 'fclass'], ['motorway', 'trunk', 'primary'], 1.4, 0.5],
  15, ['match', ['get', 'fclass'], ['motorway', 'trunk', 'primary'], 4, ['secondary', 'tertiary'], 3, 1.8],
]

const isPoly: FilterSpecification = ['match', ['geometry-type'], ['Polygon', 'MultiPolygon'], true, false]
const isLine: FilterSpecification = ['match', ['geometry-type'], ['LineString', 'MultiLineString'], true, false]

function before(map: MlMap, id: string): string | undefined {
  const i = STACK.indexOf(id)
  for (const later of STACK.slice(i + 1)) {
    const first = MAP_LAYERS[later]?.[0]
    if (first && map.getLayer(first)) return first
  }
  return undefined
}

export function setVisible(map: MlMap, id: string, visible: boolean) {
  for (const l of MAP_LAYERS[id] ?? []) if (map.getLayer(l)) map.setLayoutProperty(l, 'visibility', visible ? 'visible' : 'none')
}

export function removeAll(map: MlMap) {
  for (const id of Object.keys(MAP_LAYERS)) {
    for (const l of [...MAP_LAYERS[id]].reverse()) if (map.getLayer(l)) map.removeLayer(l)
    const src = id === 'focus' ? 'focus' : id
    if (map.getSource(src)) map.removeSource(src)
  }
}

export function addRaster(map: MlMap, id: string, url: string, coordinates: [[number, number], [number, number], [number, number], [number, number]]) {
  map.addSource(id, { type: 'image', url, coordinates })
  map.addLayer({ id: `${id}:img`, type: 'raster', source: id, paint: { 'raster-opacity': 0.85, 'raster-fade-duration': 0 } }, before(map, id))
}

export function addVector(map: MlMap, id: string, data: FeatureCollection, t: number) {
  const clustered = id === 'buildings' || id === 'sites' || id === 'fire_stations'
  map.addSource(id, {
    type: 'geojson',
    data,
    ...(clustered
      ? { cluster: true, clusterRadius: id === 'buildings' ? 46 : 52, clusterMaxZoom: id === 'buildings' ? 13 : 11, clusterProperties: { minEta: ['min', ['coalesce', ['get', 'eta_min'], NEVER]] } }
      : {}),
  })
  const b = before(map, id)
  if (clustered) {
    const size: ExpressionSpecification = ['step', ['get', 'point_count'], 1.25, 10, 1.5, 50, 1.8, 250, 2.15]
    map.addLayer({
      id: `${id}:clusters`, type: 'symbol', source: id, filter: ['has', 'point_count'],
      layout: { 'icon-image': clusterIcon(id, t), 'icon-size': size, 'icon-allow-overlap': true },
    }, b)
    map.addLayer({
      id: `${id}:count`, type: 'symbol', source: id, filter: ['has', 'point_count'],
      layout: {
        'text-field': ['get', 'point_count_abbreviated'], 'text-font': ['Open Sans Semibold'], 'text-size': 12.5,
        'text-anchor': 'top', 'text-offset': ['step', ['get', 'point_count'], ['literal', [0, 1.1]], 10, ['literal', [0, 1.3]], 50, ['literal', [0, 1.55]], 250, ['literal', [0, 1.8]]],
        'text-allow-overlap': true,
      },
      paint: { 'text-color': '#ffffff', 'text-halo-color': '#551530', 'text-halo-width': 2.2 },
    }, b)
  }
  const add = (spec: Parameters<MlMap['addLayer']>[0]) => map.addLayer(spec, b)
  switch (id) {
    case 'polygons':
      add({ id: 'polygons:casing', type: 'line', source: id, paint: { 'line-color': '#ffffff', 'line-width': 3.4, 'line-opacity': 0.5 } })
      add({ id: 'polygons:fill', type: 'fill', source: id, paint: { 'fill-color': HOUR_RAMP, 'fill-opacity': 0.26 } })
      add({ id: 'polygons:line', type: 'line', source: id, paint: { 'line-color': HOUR_RAMP, 'line-width': 1.9 } })
      add({ id: 'polygons:current', type: 'line', source: id, paint: { 'line-color': '#ffffff', 'line-width': 3.2 } })
      break
    case 'buildings':
      add({
        id: 'buildings:dots', type: 'circle', source: id, minzoom: 12, filter: single,
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 11, 1.1, 14, 2.4, 17, 5],
          'circle-color': etaColor(t),
          'circle-opacity': 0.92,
        },
      })
      add({
        id: 'buildings:icons', type: 'symbol', source: id, minzoom: 14, filter: buildingFilter(t),
        layout: { 'icon-image': buildingIcon(t), 'icon-size': ['interpolate', ['linear'], ['zoom'], 14, 0.5, 18, 0.95], 'icon-allow-overlap': false, 'icon-padding': 2 },
      })
      break
    case 'sites':
      add({
        id: 'sites:dots', type: 'symbol', source: id, filter: single,
        layout: { 'icon-image': siteIcon(t), 'icon-size': ['interpolate', ['linear'], ['zoom'], 8, 0.7, 15, 1], 'icon-allow-overlap': true },
      })
      break
    case 'fire_stations':
      add({
        id: 'fire_stations:dots', type: 'symbol', source: id, filter: single,
        layout: { 'icon-image': 'station', 'icon-size': ['interpolate', ['linear'], ['zoom'], 8, 0.7, 15, 1], 'icon-allow-overlap': true },
      })
      break
    case 'roads':
      add({
        id: 'roads:line', type: 'line', source: id, minzoom: 9,
        layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': reachedOr(t, '#ff3b30', '#f4f1e8'), 'line-width': ROAD_WIDTH, 'line-opacity': 0.9 },
      })
      add({
        id: 'roads:icons', type: 'symbol', source: id, minzoom: 11, filter: roadFilter(t),
        layout: { 'symbol-placement': 'line-center', 'icon-image': roadIcon(t), 'icon-size': ['interpolate', ['linear'], ['zoom'], 11, 0.6, 16, 1], 'icon-allow-overlap': false, 'icon-padding': 12 },
      })
      break
    case 'water':
      add({ id: 'water:fill', type: 'fill', source: id, filter: isPoly, paint: { 'fill-color': '#4aa3ff', 'fill-opacity': 0.45 } })
      add({ id: 'water:line', type: 'line', source: id, filter: isLine, paint: { 'line-color': '#4aa3ff', 'line-width': 1.6 } })
      break
    case 'power':
      add({ id: 'power:line', type: 'line', source: id, paint: { 'line-color': reachedOr(t, '#ff3b30', '#ffd000'), 'line-width': 2, 'line-dasharray': [3, 2] } })
      break
    case 'gas':
      add({ id: 'gas:line', type: 'line', source: id, paint: { 'line-color': reachedOr(t, '#ff3b30', '#c084fc'), 'line-width': 2.4, 'line-dasharray': [3, 2] } })
      break
    case 'wui':
      add({ id: 'wui:fill', type: 'fill', source: id, paint: { 'fill-color': '#e11d8a', 'fill-opacity': 0.22 } })
      add({ id: 'wui:line', type: 'line', source: id, paint: { 'line-color': '#e11d8a', 'line-width': 1.2, 'line-dasharray': [2, 2] } })
      break
  }
}

export function addFocus(map: MlMap) {
  map.addSource('focus', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
  map.addLayer({ id: 'focus:fill', type: 'fill', source: 'focus', paint: { 'fill-color': '#ffffff', 'fill-opacity': 0.12 } })
  map.addLayer({ id: 'focus:line', type: 'line', source: 'focus', paint: { 'line-color': '#ffffff', 'line-width': 2.5, 'line-dasharray': [2, 2] } })
}

/** The polygon time (minutes) to highlight for slider time t: last perimeter not after t. */
export function currentPolygonTime(times: number[], t: number): number {
  let cur = times[0] ?? 0
  for (const x of times) if (x <= t + 1e-6) cur = x
  return cur
}

/** Re-style everything that depends on the slider time. */
export function applyTime(map: MlMap, t: number, polyTimes: number[]) {
  const paint = (layer: string, prop: 'circle-color' | 'line-color', value: ExpressionSpecification) => {
    if (map.getLayer(layer)) map.setPaintProperty(layer, prop, value)
  }
  if (map.getLayer('buildings:icons')) {
    map.setFilter('buildings:icons', buildingFilter(t))
    map.setLayoutProperty('buildings:icons', 'icon-image', buildingIcon(t))
  }
  if (map.getLayer('roads:icons')) {
    map.setFilter('roads:icons', roadFilter(t))
    map.setLayoutProperty('roads:icons', 'icon-image', roadIcon(t))
  }
  if (map.getLayer('sites:dots')) map.setLayoutProperty('sites:dots', 'icon-image', siteIcon(t))
  for (const id of ['buildings', 'sites']) {
    if (map.getLayer(`${id}:clusters`)) map.setLayoutProperty(`${id}:clusters`, 'icon-image', clusterIcon(id, t))
  }
  paint('buildings:dots', 'circle-color', etaColor(t))
  paint('roads:line', 'line-color', reachedOr(t, '#ff3b30', '#f4f1e8'))
  paint('power:line', 'line-color', reachedOr(t, '#ff3b30', '#ffd000'))
  paint('gas:line', 'line-color', reachedOr(t, '#ff3b30', '#c084fc'))
  if (map.getLayer('polygons:fill')) {
    const cur = currentPolygonTime(polyTimes, t)
    const upTo: FilterSpecification = ['<=', ['get', 'time_min'], cur + 1e-6]
    const only: FilterSpecification = ['==', ['get', 'time_min'], cur]
    map.setFilter('polygons:casing', upTo)
    map.setFilter('polygons:line', upTo)
    map.setFilter('polygons:fill', only)
    map.setFilter('polygons:current', only)
  }
}
