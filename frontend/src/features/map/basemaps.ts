import type { StyleSpecification } from 'maplibre-gl'

export type BasemapId = 'ign' | 'esri' | 'plan'

export const BASEMAPS: { id: BasemapId; label: string }[] = [
  { id: 'ign', label: 'Satellite IGN' },
  { id: 'esri', label: 'Satellite Esri' },
  { id: 'plan', label: 'Plan' },
]

const IGN =
  'https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/jpeg'

/** Base style: every basemap is a raster source; visibility is toggled at runtime. */
export function baseStyle(initial: BasemapId): StyleSpecification {
  const vis = (id: BasemapId) => (id === initial ? 'visible' : 'none') as 'visible' | 'none'
  return {
    version: 8,
    glyphs: 'https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf',
    sources: {
      ign: {
        type: 'raster',
        tiles: [IGN],
        tileSize: 256,
        maxzoom: 19,
        attribution: '© IGN — Géoplateforme',
      },
      esri: {
        type: 'raster',
        tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
        tileSize: 256,
        maxzoom: 19,
        attribution: 'Imagery © Esri, Maxar, Earthstar Geographics',
      },
      plan: {
        type: 'raster',
        tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
        tileSize: 256,
        maxzoom: 19,
        attribution: '© OpenStreetMap contributors',
      },
      labels: {
        type: 'raster',
        tiles: ['https://services.arcgisonline.com/arcgis/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}'],
        tileSize: 256,
        maxzoom: 19,
      },
    },
    layers: [
      { id: 'base-plan', type: 'raster', source: 'plan', layout: { visibility: vis('plan') } },
      { id: 'base-esri', type: 'raster', source: 'esri', layout: { visibility: vis('esri') } },
      { id: 'base-ign', type: 'raster', source: 'ign', layout: { visibility: vis('ign') } },
      { id: 'base-labels', type: 'raster', source: 'labels', layout: { visibility: 'visible' }, paint: { 'raster-opacity': 0.9 } },
    ],
  }
}

export function setBasemap(map: import('maplibre-gl').Map, id: BasemapId) {
  for (const b of BASEMAPS) {
    map.setLayoutProperty(`base-${b.id}`, 'visibility', b.id === id ? 'visible' : 'none')
  }
  // place names are only useful over imagery; the plan basemap has its own labels
  map.setLayoutProperty('base-labels', 'visibility', id === 'plan' ? 'none' : 'visible')
}

/** Dim or restore the imagery (percent of normal brightness). */
export function setBrightness(map: import('maplibre-gl').Map, pct: number) {
  for (const b of BASEMAPS) map.setPaintProperty(`base-${b.id}`, 'raster-brightness-max', pct / 100)
}
