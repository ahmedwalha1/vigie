# Frontend

React 19 + TypeScript + Vite + MapLibre GL. French UI, dark/light themes, brand colour `#551530` (EDHEC / Climate Innov).

```
src/
  main.tsx, App.tsx          app shell and top-level state
  api/                       typed client (client.ts), SSE streaming, shared types
  components/                Header, SidePanel
  features/
    map/                     MapView, layer definitions, LayerPanel, Legend, TimeSlider, basemaps
    findings/ brief/ chat/   side-panel tabs
    incidents/               incident list and creation dialog
  lib/                       formatting helpers, minimal Markdown renderer
  styles/                    tokens.css (design tokens), app.css (components)
public/brand/                logos (transparent PNG), see docs/04-design-brief.md
```

Commands: `npm install`, `npm run dev` (proxies the API on :8001), `npm run build` (type-check + bundle into `dist/`,
which the backend serves at `/`). `predev`/`prebuild` copy the MapLibre worker files to `public/maplibre/`.
