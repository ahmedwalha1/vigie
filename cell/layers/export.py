"""Map-layer export for the web UI: clipped, simplified GeoJSON and PNG overlays (F-9, FR-54).

The UI never reads raw caches. Everything here is derived once per incident, clipped to the
fire bounding box plus a margin, and written under ``<incident>/layers/``.
"""

from __future__ import annotations

import io
import json
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import pyproj
import rasterio
import shapely
from PIL import Image
from rasterio.transform import array_bounds
from rasterio.warp import Resampling, calculate_default_transform, reproject
from rasterio.windows import Window, from_bounds
from rasterio.windows import bounds as window_bounds

INTERVAL_MIN = 30.0  # spacing of the perimeters served to the map
MARGIN_M = 2000.0  # clip margin around the fire
POLY_SIMPLIFY_M = 20.0
NON_VEHICLE_ROADS = {"footway", "path", "steps", "cycleway", "pedestrian", "bridleway"}

# id -> (label, group, kind, default_on, geometry)
CATALOG: dict[str, dict[str, Any]] = {
    "polygons": {"label": "Périmètres du feu (par tranche de 30 min)", "group": "Simulation", "kind": "vector", "default": True},
    "toa": {"label": "Heure d'arrivée du feu (ETA)", "group": "Simulation", "kind": "raster", "default": False},
    "buildings": {"label": "Bâtiments (colorés selon l'ETA)", "group": "Enjeux", "kind": "vector", "default": True},
    "sites": {"label": "Sites sensibles", "group": "Enjeux", "kind": "vector", "default": True},
    "wui": {"label": "Interface habitat-forêt (WUI)", "group": "Enjeux", "kind": "vector", "default": False},
    "roads": {"label": "Routes (coupées par le feu)", "group": "Réseau", "kind": "vector", "default": True},
    "water": {"label": "Points et cours d'eau", "group": "Réseau", "kind": "vector", "default": False},
    "power": {"label": "Lignes électriques", "group": "Dangers", "kind": "vector", "default": False},
    "gas": {"label": "Gaz et hydrocarbures", "group": "Dangers", "kind": "vector", "default": False},
    "fire_stations": {"label": "Casernes de pompiers", "group": "Réseau", "kind": "vector", "default": True},
    "fuel": {"label": "Combustible (végétation)", "group": "Terrain", "kind": "raster", "default": False},
    "slope": {"label": "Pente", "group": "Terrain", "kind": "raster", "default": False},
}

_OSM = "osm"
_SOURCES: dict[str, Callable[[Path, Path], Path]] = {
    "polygons": lambda inc, cache: inc / "polygons.gpkg",
    "toa": lambda inc, cache: inc / "toa.tif",
    "buildings": lambda inc, cache: cache / _OSM / "buildings.gpkg",
    "sites": lambda inc, cache: cache / _OSM / "sites.gpkg",
    "wui": lambda inc, cache: cache / "wui" / "wui.gpkg",
    "roads": lambda inc, cache: cache / _OSM / "roads.gpkg",
    "water": lambda inc, cache: cache / _OSM / "water.gpkg",
    "power": lambda inc, cache: cache / _OSM / "power.gpkg",
    "gas": lambda inc, cache: cache / _OSM / "gas.gpkg",
    "fire_stations": lambda inc, cache: cache / _OSM / "fire_stations.gpkg",
    "fuel": lambda inc, cache: cache / "fuel" / "fuel.tif",
    "slope": lambda inc, cache: cache / "dem" / "slope.tif",
}

_to_4326 = pyproj.Transformer.from_crs("EPSG:2154", "EPSG:4326", always_xy=True)
_from_4326 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:2154", always_xy=True)
_m_to_4326 = pyproj.Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)


def source_path(name: str, inc_dir: Path, cache_root: Path) -> Path:
    return _SOURCES[name](inc_dir, cache_root)


def catalog(inc_dir: Path, cache_root: Path) -> list[dict[str, Any]]:
    """Layer list with availability (a layer is available when its source file exists)."""
    return [
        {"id": k, **v, "available": source_path(k, inc_dir, cache_root).exists()}
        for k, v in CATALOG.items()
    ]


def _out_dir(inc_dir: Path) -> Path:
    d = inc_dir / "layers"
    d.mkdir(exist_ok=True)
    return d


def _fresh(out: Path, *inputs: Path) -> bool:
    return out.exists() and all(out.stat().st_mtime >= p.stat().st_mtime for p in inputs if p.exists())


def fire_bbox_2154(inc_dir: Path) -> tuple[float, float, float, float]:
    """Fire extent + margin in EPSG:2154."""
    info = pyogrio.read_info(inc_dir / "polygons.gpkg", layer="steps")
    x0, y0, x1, y1 = (float(v) for v in info["total_bounds"])
    return (x0 - MARGIN_M, y0 - MARGIN_M, x1 + MARGIN_M, y1 + MARGIN_M)


def bbox_4326(inc_dir: Path) -> list[float]:
    x0, y0, x1, y1 = fire_bbox_2154(inc_dir)
    lon0, lat0 = _to_4326.transform(x0, y0)
    lon1, lat1 = _to_4326.transform(x1, y1)
    return [lon0, lat0, lon1, lat1]


class ToaSampler:
    """Vectorised point lookup in the ToA GeoTIFF (minutes since t0, NaN when never reached)."""

    def __init__(self, path: Path) -> None:
        with rasterio.open(path) as src:
            self.data = src.read(1).astype("float64")
            self.transform = src.transform
            nodata = src.nodata
        if nodata is not None:
            self.data[self.data == nodata] = np.nan
        self.h, self.w = self.data.shape

    def sample(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        col = np.floor((x - self.transform.c) / self.transform.a).astype(int)
        row = np.floor((y - self.transform.f) / self.transform.e).astype(int)
        ok = (row >= 0) & (row < self.h) & (col >= 0) & (col < self.w)
        out = np.full(x.shape, np.nan)
        out[ok] = self.data[row[ok], col[ok]]
        return out


def _write_geojson(gdf: gpd.GeoDataFrame, out: Path, precision: float = 1e-6) -> None:
    g = gdf.to_crs("EPSG:4326").copy()
    g["geometry"] = shapely.set_precision(g.geometry.values, precision)
    g = g[~g.geometry.is_empty]
    out.write_text(g.to_json(drop_id=True), encoding="utf-8")


def _num(a: np.ndarray, nd: int = 1) -> list[float | None]:
    return [None if not np.isfinite(v) else round(float(v), nd) for v in a]


# ---------------------------------------------------------------- vector layers

def _polygons(inc_dir: Path, out: Path) -> None:
    gdf = gpd.read_file(inc_dir / "polygons.gpkg", layer="steps").to_crs("EPSG:2154")
    t = gdf["time_min"].to_numpy(dtype=float)
    targets = np.arange(0.0, t.max() + 1e-6, INTERVAL_MIN)
    idx = sorted({int(np.abs(t - x).argmin()) for x in targets} | {int(t.argmax())})
    sel = gdf.iloc[idx].copy()
    sel["geometry"] = sel.geometry.simplify(POLY_SIMPLIFY_M, preserve_topology=True)
    sel["area_ha"] = (sel.geometry.area / 1e4).round(1)
    sel["hour"] = (sel["time_min"] / 60.0).round(2)
    _write_geojson(sel[["time_min", "hour", "area_ha", "geometry"]], out)


def _clip(path: Path, bbox: tuple[float, float, float, float], layer: str | None = None) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(path, bbox=bbox, layer=layer) if layer else gpd.read_file(path, bbox=bbox)
    return gdf.set_crs("EPSG:2154") if gdf.crs is None else gdf.to_crs("EPSG:2154")


def _with_eta_points(gdf: gpd.GeoDataFrame, toa: ToaSampler | None) -> gpd.GeoDataFrame:
    pts = gdf.geometry.representative_point() if len(gdf) else gdf.geometry
    gdf = gdf.copy()
    gdf["geometry"] = pts
    gdf["eta_min"] = _num(toa.sample(pts.x.to_numpy(), pts.y.to_numpy())) if (toa and len(gdf)) else None
    return gdf


def _with_eta_lines(gdf: gpd.GeoDataFrame, toa: ToaSampler | None) -> gpd.GeoDataFrame:
    gdf = gdf.copy()
    if toa is None or not len(gdf):
        gdf["eta_min"] = None
        return gdf
    dense = shapely.segmentize(gdf.geometry.values, 25.0)
    coords, idx = shapely.get_coordinates(dense, return_index=True)
    vals = toa.sample(coords[:, 0], coords[:, 1])
    first = pd.Series(vals).groupby(idx).min()  # NaN-skipping minimum
    eta = np.full(len(gdf), np.nan)
    eta[first.index.to_numpy()] = first.to_numpy()
    gdf["eta_min"] = _num(eta)
    return gdf


MAJOR_ROADS = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link", "primary_link", "secondary_link"}
# minimum map zoom at which a layer is worth loading for an arbitrary viewport
VIEWPORT_MIN_ZOOM = {"wui": 11.0, "water": 10.0}
BUILDINGS_ALL_ZOOM = 12.0  # below this zoom only buildings the fire reaches are served (the map clusters them)
VIEWPORT_MAX_FEATURES = 40_000


@lru_cache(maxsize=4)
def _toa_cached(path: str, mtime: float) -> ToaSampler:
    return ToaSampler(Path(path))


def _toa(inc_dir: Path) -> ToaSampler | None:
    p = inc_dir / "toa.tif"
    return _toa_cached(str(p), p.stat().st_mtime) if p.exists() else None


def _prepare(name: str, gdf: gpd.GeoDataFrame, toa: ToaSampler | None, major_only: bool = False) -> gpd.GeoDataFrame:
    """Attribute selection, simplification and ETA sampling for one vector layer."""
    if name == "buildings":
        return _with_eta_points(gdf, toa)[["type", "eta_min", "geometry"]]
    if name == "sites":
        gdf = _with_eta_points(gdf, toa)[["name", "site_kind", "evac_time_min", "eta_min", "geometry"]]
        gdf["evac_window_min"] = (pd.to_numeric(gdf["eta_min"]) - gdf["evac_time_min"].astype(float)).round(1)
        return gdf
    if name == "roads":
        gdf = gdf[~gdf["fclass"].isin(NON_VEHICLE_ROADS)]
        if major_only:
            gdf = gdf[gdf["fclass"].isin(MAJOR_ROADS)]
        gdf = gdf.assign(geometry=gdf.geometry.simplify(3.0, preserve_topology=False))
        return _with_eta_lines(gdf, toa)[["fclass", "name", "eta_min", "geometry"]]
    if name in ("power", "gas"):
        gdf = _with_eta_lines(gdf, toa)
        return gdf[[c for c in ("power", "voltage", "eta_min", "geometry") if c in gdf.columns]]
    if name == "water":
        gdf = gdf.assign(geometry=gdf.geometry.simplify(5.0, preserve_topology=True))
        return gdf[[c for c in ("name", "geometry") if c in gdf.columns]]
    if name == "wui":
        return gdf.assign(geometry=gdf.geometry.simplify(10.0, preserve_topology=True))[["geometry"]]
    if name == "fire_stations":
        return gdf[[c for c in ("name", "geometry") if c in gdf.columns]]
    return gdf


def _vector(name: str, inc_dir: Path, cache_root: Path, out: Path) -> None:
    if name == "polygons":
        _polygons(inc_dir, out)
        return
    gdf = _clip(source_path(name, inc_dir, cache_root), fire_bbox_2154(inc_dir))
    _write_geojson(_prepare(name, gdf, _toa(inc_dir)), out)


def vector_viewport(name: str, inc_dir: Path, cache_root: Path, bbox_4326: tuple[float, float, float, float], zoom: float) -> str:
    """GeoJSON of any layer inside a viewport (whole département reachable), size-capped.

    Returns an empty collection with ``truncated`` set when the viewport is too dense for the zoom.
    """
    src = source_path(name, inc_dir, cache_root)
    if not src.exists():
        raise FileNotFoundError(name)
    empty = {"type": "FeatureCollection", "features": [], "truncated": True}
    if zoom < VIEWPORT_MIN_ZOOM.get(name, 0.0):
        return json.dumps(empty)
    if name == "buildings" and zoom < BUILDINGS_ALL_ZOOM:
        # wide view: only buildings the fire reaches, from the cached fire-area export (fast)
        fc = json.loads(vector_path(name, inc_dir, cache_root).read_text(encoding="utf-8"))
        fc["features"] = [f for f in fc["features"] if f["properties"].get("eta_min") is not None]
        return json.dumps(fc)
    x0, y0 = _from_4326.transform(bbox_4326[0], bbox_4326[1])
    x1, y1 = _from_4326.transform(bbox_4326[2], bbox_4326[3])
    gdf = _clip(src, (x0, y0, x1, y1))
    if len(gdf) > VIEWPORT_MAX_FEATURES * 4 and not (name == "buildings" and zoom < BUILDINGS_ALL_ZOOM):
        return json.dumps(empty)
    out = _prepare(name, gdf, _toa(inc_dir), major_only=(name == "roads" and zoom < 11))
    if name == "buildings" and zoom < BUILDINGS_ALL_ZOOM:
        out = out[out["eta_min"].notna()]
    if len(out) > VIEWPORT_MAX_FEATURES:
        return json.dumps(empty)
    g = out.to_crs("EPSG:4326").copy()
    g["geometry"] = shapely.set_precision(g.geometry.values, 1e-5)
    return g[~g.geometry.is_empty].to_json(drop_id=True)


def vector_path(name: str, inc_dir: Path, cache_root: Path) -> Path:
    """Path of the exported GeoJSON, (re)built when stale. Raises FileNotFoundError if no source."""
    src = source_path(name, inc_dir, cache_root)
    if not src.exists():
        raise FileNotFoundError(name)
    out = _out_dir(inc_dir) / f"{name}.geojson"
    if not _fresh(out, src, inc_dir / "toa.tif"):
        _vector(name, inc_dir, cache_root, out)
    return out


# ---------------------------------------------------------------- raster overlays

def _ramp(values: np.ndarray, stops: list[tuple[float, tuple[int, int, int]]]) -> np.ndarray:
    xs = [s[0] for s in stops]
    return np.stack([np.interp(values, xs, [s[1][c] for s in stops]) for c in range(3)], axis=-1)


_FUEL_COLORS = {1: (22, 101, 52), 2: (132, 204, 22), 3: (52, 160, 100), 4: (202, 162, 40), 5: (240, 224, 130)}


def _colorize(name: str, a: np.ndarray) -> np.ndarray:
    rgba = np.zeros(a.shape + (4,), dtype=np.uint8)
    valid = np.isfinite(a)
    if name == "toa":
        rgb = _ramp(np.nan_to_num(a), [(0, (255, 228, 94)), (180, (255, 154, 60)), (360, (229, 72, 77)), (540, (181, 23, 158)), (720, (85, 21, 48))])
        alpha = 0.8
    elif name == "slope":
        valid &= a >= 5
        rgb = _ramp(np.nan_to_num(a), [(5, (255, 255, 178)), (20, (253, 141, 60)), (35, (189, 0, 38)), (50, (80, 0, 20))])
        alpha = 0.6
    else:  # fuel (categorical)
        rgb = np.zeros(a.shape + (3,))
        valid &= a > 0
        for code, col in _FUEL_COLORS.items():
            rgb[np.nan_to_num(a) == code] = col
        alpha = 0.7
    rgba[..., :3] = rgb.astype(np.uint8)
    rgba[..., 3] = np.where(valid, int(alpha * 255), 0)
    return rgba


def raster_files(name: str, inc_dir: Path, cache_root: Path) -> tuple[Path, Path]:
    """(png, meta.json) paths for a raster overlay, (re)built when stale."""
    src = source_path(name, inc_dir, cache_root)
    if not src.exists():
        raise FileNotFoundError(name)
    d = _out_dir(inc_dir)
    png, meta = d / f"{name}.png", d / f"{name}.meta.json"
    if _fresh(png, src) and meta.exists():
        return png, meta

    bbox = fire_bbox_2154(inc_dir)
    categorical = name == "fuel"
    with rasterio.open(src) as ds:
        win = from_bounds(*bbox, transform=ds.transform).round_offsets().round_lengths()
        win = win.intersection(Window(0, 0, ds.width, ds.height))
        data = ds.read(1, window=win).astype("float32")
        nodata = ds.nodata
        if nodata is not None:
            data[data == nodata] = np.nan
        src_tr = ds.window_transform(win)
        wb = window_bounds(win, ds.transform)
        dst_tr, w, h = calculate_default_transform(ds.crs, "EPSG:3857", int(win.width), int(win.height), *wb)
        dst = np.full((h, w), np.nan, dtype="float32")
        reproject(
            data, dst, src_transform=src_tr, src_crs=ds.crs, dst_transform=dst_tr, dst_crs="EPSG:3857",
            resampling=Resampling.nearest if categorical else Resampling.bilinear,
            src_nodata=np.nan, dst_nodata=np.nan,
        )
    west, south, east, north = array_bounds(h, w, dst_tr)
    (lw, ls), (le, ln) = _m_to_4326.transform(west, south), _m_to_4326.transform(east, north)
    buf = io.BytesIO()
    Image.fromarray(_colorize(name, dst), "RGBA").save(buf, "PNG", optimize=True)
    png.write_bytes(buf.getvalue())
    meta.write_text(json.dumps({"coordinates": [[lw, ln], [le, ln], [le, ls], [lw, ls]]}), encoding="utf-8")
    return png, meta


def raster_viewport(name: str, inc_dir: Path, cache_root: Path, bbox_4326: tuple[float, float, float, float], px: int = 1024) -> bytes:
    """PNG (EPSG:3857, exactly the viewport box) of a raster layer for any area of the département."""
    src = source_path(name, inc_dir, cache_root)
    if not src.exists():
        raise FileNotFoundError(name)
    mx0, my0 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True).transform(bbox_4326[0], bbox_4326[1])
    mx1, my1 = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True).transform(bbox_4326[2], bbox_4326[3])
    w = px
    h = max(16, min(px, int(round(px * (my1 - my0) / (mx1 - mx0)))))
    dst = np.full((h, w), np.nan, dtype="float32")
    with rasterio.open(src) as ds:
        nodata = ds.nodata
        reproject(
            rasterio.band(ds, 1), dst, dst_transform=rasterio.transform.from_bounds(mx0, my0, mx1, my1, w, h), dst_crs="EPSG:3857",
            resampling=Resampling.nearest if name == "fuel" else Resampling.bilinear, dst_nodata=np.nan,
            src_nodata=nodata,
        )
    if nodata is not None:
        dst[dst == nodata] = np.nan
    buf = io.BytesIO()
    Image.fromarray(_colorize(name, dst), "RGBA").save(buf, "PNG")
    return buf.getvalue()
