// maplibre-gl 6 loads its web worker (an ES module plus a shared chunk) by URL.
// Bundlers do not emit those files, so copy them to public/ and point maplibre at them (see MapView).
import { copyFileSync, mkdirSync } from 'node:fs'

const from = new URL('../node_modules/maplibre-gl/dist/', import.meta.url)
const to = new URL('../public/maplibre/', import.meta.url)
mkdirSync(to, { recursive: true })
for (const f of ['maplibre-gl-worker.mjs', 'maplibre-gl-shared.mjs']) copyFileSync(new URL(f, from), new URL(f, to))
