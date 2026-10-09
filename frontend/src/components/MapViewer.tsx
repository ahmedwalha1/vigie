import React, { useEffect, useRef, useState } from 'react'
import * as maplibregl from 'maplibre-gl'
import { type Finding, getLayerGeoJson, queryEtaPoint } from '../api'

interface MapViewerProps {
  incidentId: string | null
  currentHourMin: number
  selectedFinding: Finding | null
  activeLayers: Record<string, boolean>
  focusPoint: [number, number] | null
  onSetFocusPoint: (pt: [number, number] | null) => void
}

export const MapViewer: React.FC<MapViewerProps> = ({
  incidentId,
  currentHourMin,
  selectedFinding,
  onSetFocusPoint,
}) => {
  const mapContainer = useRef<HTMLDivElement>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const [etaResult, setEtaResult] = useState<{ lon: number; lat: number; eta: number | null } | null>(null)

  // Initialize Map
  useEffect(() => {
    if (!mapContainer.current || mapRef.current) return

    const map = new maplibregl.Map({
      container: mapContainer.current,
      style: {
        version: 8,
        sources: {
          'osm-tiles': {
            type: 'raster',
            tiles: [
              'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
            ],
            tileSize: 256,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
          },
        },
        layers: [
          {
            id: 'osm-layer',
            type: 'raster',
            source: 'osm-tiles',
            minzoom: 0,
            maxzoom: 19,
          },
        ],
      },
      center: [2.67, 43.1],
      zoom: 12,
    })

    map.addControl(new maplibregl.NavigationControl(), 'top-left')
    map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-left')

    // Click on map to get ETA or set spatial focus
    map.on('click', async (e: maplibregl.MapMouseEvent) => {
      const { lng, lat } = e.lngLat
      onSetFocusPoint([lng, lat])

      if (incidentId) {
        try {
          const res = await queryEtaPoint(incidentId, lng, lat)
          setEtaResult({ lon: lng, lat: lat, eta: res?.eta_min ?? null })
        } catch {
          setEtaResult(null)
        }
      }
    })

    mapRef.current = map

    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [])

  // Load and update Polygons layer
  useEffect(() => {
    const map = mapRef.current
    if (!map || !incidentId) return

    const loadData = async () => {
      const data = await getLayerGeoJson(incidentId, 'polygons')
      if (!data || !map.isStyleLoaded()) return

      if (map.getSource('fire-polygons')) {
        ;(map.getSource('fire-polygons') as maplibregl.GeoJSONSource).setData(data)
      } else {
        map.addSource('fire-polygons', { type: 'geojson', data })

        map.addLayer({
          id: 'fire-polygons-fill',
          type: 'fill',
          source: 'fire-polygons',
          paint: {
            'fill-color': [
              'interpolate',
              ['linear'],
              ['get', 'time_min'],
              0, '#ef4444',
              120, '#f97316',
              360, '#eab308',
              720, '#84cc16',
            ],
            'fill-opacity': 0.35,
          },
        })

        map.addLayer({
          id: 'fire-polygons-line',
          type: 'line',
          source: 'fire-polygons',
          paint: {
            'line-color': '#dc2626',
            'line-width': 1.5,
          },
        })
      }

      // Fit bounds
      if (data.features && data.features.length > 0) {
        const bounds = new maplibregl.LngLatBounds()
        data.features.forEach((f: any) => {
          if (f.geometry?.type === 'Polygon') {
            f.geometry.coordinates[0].forEach((c: any) => bounds.extend(c))
          }
        })
        if (!bounds.isEmpty()) {
          map.fitBounds(bounds, { padding: 40 })
        }
      }
    }

    if (map.isStyleLoaded()) {
      loadData()
    } else {
      map.once('load', loadData)
    }
  }, [incidentId])

  // Filter polygons by Time Slider (currentHourMin)
  useEffect(() => {
    const map = mapRef.current
    if (!map || !map.getLayer('fire-polygons-fill')) return

    map.setFilter('fire-polygons-fill', ['<=', ['get', 'time_min'], currentHourMin])
    map.setFilter('fire-polygons-line', ['<=', ['get', 'time_min'], currentHourMin])
  }, [currentHourMin])

  // Zoom to selected finding
  useEffect(() => {
    const map = mapRef.current
    if (!map || !selectedFinding) return

    const coords = selectedFinding.geometry_ref?.coordinates
    if (coords && coords.length >= 2) {
      map.flyTo({ center: [coords[0], coords[1]], zoom: 15 })
    }
  }, [selectedFinding])

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      <div ref={mapContainer} style={{ width: '100%', height: '100%' }} />

      {/* ETA Tooltip Popup Overlay */}
      {etaResult && (
        <div
          style={{
            position: 'absolute',
            bottom: 30,
            left: 20,
            background: 'var(--bg-secondary)',
            color: 'var(--text-primary)',
            padding: '10px 14px',
            borderRadius: 8,
            boxShadow: '0 4px 12px rgba(0,0,0,0.3)',
            border: '1px solid var(--border-color)',
            fontSize: 13,
            zIndex: 10,
          }}
        >
          <strong>Point inspecté :</strong> {etaResult.lat.toFixed(4)}°N, {etaResult.lon.toFixed(4)}°E
          <div style={{ marginTop: 4 }}>
            Délai d'atteinte (ETA) :{' '}
            <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--fire-orange)' }}>
              {etaResult.eta !== null ? `${etaResult.eta.toFixed(0)} min` : 'Non atteint'}
            </span>
          </div>
          <button
            onClick={() => setEtaResult(null)}
            style={{
              marginTop: 6,
              background: 'none',
              border: 'none',
              color: 'var(--accent-blue)',
              cursor: 'pointer',
              fontSize: 11,
            }}
          >
            Fermer
          </button>
        </div>
      )}
    </div>
  )
}
